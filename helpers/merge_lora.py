"""
Merge LoRA adapters with base model and save with classification head.

Usage:
    python helpers/merge_lora.py \\
        --checkpoint models/v1/outputs/checkpoint-120 \\
        --output models/v1/merged_model \\
        --base-model allenai/OLMo-3-1025-7B
"""

import argparse
import os
from pathlib import Path

import torch
import torch.nn as nn
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from safetensors.torch import load_file


class ClassificationWrapper(nn.Module):
    """Wraps the model with a binary classification head using mean pooling."""

    def __init__(self, base_model):
        super().__init__()
        self.base_model = base_model

        # Get hidden size from the model config
        hidden_size = base_model.config.hidden_size

        # Binary classification head: hidden_size -> 1 logit
        self.classifier = nn.Linear(hidden_size, 1)

        # Initialize classifier weights
        nn.init.normal_(self.classifier.weight, std=0.02)
        nn.init.zeros_(self.classifier.bias)

    def gradient_checkpointing_enable(self, **kwargs):
        """Enable gradient checkpointing on the base model."""
        if hasattr(self.base_model, 'gradient_checkpointing_enable'):
            self.base_model.gradient_checkpointing_enable(**kwargs)

    def gradient_checkpointing_disable(self):
        """Disable gradient checkpointing on the base model."""
        if hasattr(self.base_model, 'gradient_checkpointing_disable'):
            self.base_model.gradient_checkpointing_disable()

    def state_dict(self, *args, **kwargs):
        """Return only the classifier state dict to avoid weight tying issues."""
        return {
            'classifier.weight': self.classifier.weight,
            'classifier.bias': self.classifier.bias,
        }

    def save_pretrained(self, save_directory, **kwargs):
        """Save the model weights (merged base + classification head)."""
        os.makedirs(save_directory, exist_ok=True)

        # Save the merged base model
        self.base_model.save_pretrained(save_directory, safe_serialization=True)

        # Save classification head separately
        classifier_path = os.path.join(save_directory, "classifier.pt")
        torch.save({
            'weight': self.classifier.weight,
            'bias': self.classifier.bias,
        }, classifier_path)

        print(f"Saved merged model and classification head to {save_directory}")

    def forward(self, input_ids, attention_mask=None, labels=None):
        # Get outputs from base model
        outputs = self.base_model(
            input_ids=input_ids,
            attention_mask=attention_mask,
            output_hidden_states=True,
            return_dict=True
        )

        # Get last hidden state (batch_size, seq_len, hidden_size)
        hidden_states = outputs.hidden_states[-1]

        # Use mean pooling over all tokens (much more robust than last token)
        if attention_mask is not None:
            # Expand attention mask to match hidden_states dimensions
            mask_expanded = attention_mask.unsqueeze(-1).expand(hidden_states.size()).float()
            # Sum hidden states, weighted by attention mask
            sum_hidden = torch.sum(hidden_states * mask_expanded, dim=1)
            # Count non-padding tokens
            sum_mask = torch.clamp(mask_expanded.sum(dim=1), min=1e-9)
            # Calculate mean and preserve dtype
            pooled_hidden = (sum_hidden / sum_mask).to(hidden_states.dtype)
        else:
            # If no attention mask, just use simple mean
            pooled_hidden = hidden_states.mean(dim=1)

        # Pass through classification head
        logits = self.classifier(pooled_hidden)  # (batch_size, 1)
        logits = logits.squeeze(-1)  # (batch_size,)

        # Calculate loss if labels provided
        loss = None
        if labels is not None:
            loss_fn = nn.BCEWithLogitsLoss()
            # Ensure labels are float for BCE loss
            labels = labels.float()
            loss = loss_fn(logits, labels)

        # Return in HuggingFace format
        return {
            'loss': loss,
            'logits': logits,
        }


def merge_lora(
    checkpoint_dir: str,
    output_dir: str,
    base_model: str = "allenai/OLMo-3-1025-7B",
    device: str = "cpu"
) -> None:
    """
    Merge LoRA adapters with base model and save.

    Args:
        checkpoint_dir: Path to LoRA checkpoint directory
        output_dir: Path to save merged model
        base_model: HuggingFace model ID for base model
        device: Device to use for merging (cpu recommended to avoid OOM)
    """
    checkpoint_dir = Path(checkpoint_dir)
    output_dir = Path(output_dir)

    # 1) Load tokenizer from checkpoint (has special tokens)
    print("[1/7] Loading tokenizer from checkpoint...")
    tok = AutoTokenizer.from_pretrained(checkpoint_dir)
    print(f"      Tokenizer loaded (vocab: {len(tok)} tokens)")

    # 2) Load base model on specified device
    print(f"\n[2/7] Loading base model on {device}...")
    base = AutoModelForCausalLM.from_pretrained(
        base_model,
        device_map={"": device},
        torch_dtype=torch.bfloat16,
    )
    print(f"      Base model loaded (original vocab: {base.config.vocab_size})")

    # 3) Resize embeddings to match checkpoint tokenizer
    print(f"\n[3/7] Resizing embeddings: {base.config.vocab_size} -> {len(tok)}...")
    base.resize_token_embeddings(len(tok))
    print("      Embeddings resized")

    # 4) Load LoRA adapters (includes modules_to_save like embed_tokens)
    print("\n[4/7] Loading LoRA adapters from checkpoint...")
    model = PeftModel.from_pretrained(
        base, checkpoint_dir,
        device_map={"": device},
        torch_dtype=torch.bfloat16,
        is_trainable=False  # Load in inference mode to properly restore saved modules
    )
    print("      LoRA adapters loaded (including saved embeddings)")

    # 5) Merge LoRA into base weights
    print("\n[5/7] Merging LoRA adapters into base model...")
    model = model.merge_and_unload()
    print("      LoRA adapters merged")

    # Wrap with classification head
    wrapped_model = ClassificationWrapper(model)

    # 6) Load classification head weights from checkpoint
    print("\n[6/7] Loading classification head from checkpoint...")
    safetensors_path = checkpoint_dir / "model.safetensors"
    if safetensors_path.exists():
        state_dict = load_file(str(safetensors_path), device=device)
        if 'classifier.weight' in state_dict and 'classifier.bias' in state_dict:
            wrapped_model.classifier.weight.data = state_dict['classifier.weight']
            wrapped_model.classifier.bias.data = state_dict['classifier.bias']
            print("      Classification head loaded successfully")
        else:
            raise ValueError(f"Classifier weights not found in {safetensors_path}")
    else:
        raise FileNotFoundError(f"model.safetensors not found in {checkpoint_dir}")

    # 7) Save the complete model
    print(f"\n[7/7] Saving merged model to {output_dir}...")
    output_dir.mkdir(parents=True, exist_ok=True)
    wrapped_model.save_pretrained(str(output_dir))
    tok.save_pretrained(str(output_dir))

    print(f"\nMerged model saved to: {output_dir}")
    print(f"Vocab size: {len(tok)} tokens")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Merge LoRA adapters with base model")
    parser.add_argument("--checkpoint", "-c", required=True,
                        help="Path to LoRA checkpoint directory")
    parser.add_argument("--output", "-o", required=True,
                        help="Path to save merged model")
    parser.add_argument("--base-model", "-b", default="allenai/OLMo-3-1025-7B",
                        help="HuggingFace model ID for base model")
    parser.add_argument("--device", "-d", default="cpu",
                        help="Device to use for merging (cpu recommended)")

    args = parser.parse_args()
    merge_lora(args.checkpoint, args.output, args.base_model, args.device)
