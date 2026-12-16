"""Savira ML helper utilities with lazy imports for heavy ML dependencies."""

from .load_data import (
    load_datasets,
    load_eval_datasets,
    load_mining_candidates,
    get_dataset_files,
    prepare_for_classification,
    add_special_tokens_to_tokenizer,
    get_dataset_features,
    DATASETS_ROOT,
    SPECIAL_TOKENS,
    SYSTEM_INSTRUCTION,
)

__all__ = [
    # Data loading
    "load_datasets",
    "load_eval_datasets",
    "load_mining_candidates",
    "get_dataset_files",
    "prepare_for_classification",
    "add_special_tokens_to_tokenizer",
    "get_dataset_features",
    "DATASETS_ROOT",
    "DATASET_FEATURES",
    "SPECIAL_TOKENS",
    "SYSTEM_INSTRUCTION",
    # Model merging (lazy-loaded to avoid requiring torch/peft for data scripts)
    "merge_lora",
    "ClassificationWrapper",
]


def __getattr__(name: str):
    if name == "DATASET_FEATURES":
        return get_dataset_features()
    if name in ("merge_lora", "ClassificationWrapper"):
        from . import merge_lora as _merge_lora

        return getattr(_merge_lora, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
