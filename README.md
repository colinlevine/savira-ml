# Savira ML

Binary classification model for prompt injection detection.

## Project Structure

```
savira-ml/
├── datasets/           # Training and evaluation data
│   ├── v1/            # Base dataset
│   ├── v2/hard-negatives/  # Mined from v1 model
│   └── v3/hard-negatives/  # Mined from v2 model
├── notebooks/          # Training and mining notebooks
│   ├── 01_v1_train.ipynb
│   ├── 02_v2_mine.ipynb
│   ├── 03_v2_train.ipynb
│   ├── 04_v3_mine.ipynb
│   ├── 05_v3_train.ipynb
│   └── 06_v3_threshold_opt.ipynb
├── helpers/            # Python utilities
│   ├── load_data.py   # Version-aware dataset loading
│   ├── merge_lora.py  # LoRA merging utilities
│   ├── save_manifest.py
│   └── mining_utils.py
├── models/             # Trained model outputs
│   ├── v1/outputs/, v1/merged_model/
│   ├── v2/outputs/, v2/merged_model/
│   └── v3/outputs/, v3/merged_model/
├── deployment/         # Production deployment configs
├── pint-benchmark/     # Benchmarking tool
├── thresholds/         # Optimized classification thresholds
└── manifests/          # Training metadata for reproducibility
```

## Quick Start

### Training v1 Model

```bash
cd notebooks
jupyter notebook 01_v1_train.ipynb
```

### Loading Datasets

```python
from helpers.load_data import load_datasets

# Load v1 data only
train, eval, stats = load_datasets(version=1)

# Load v1 + v2 hard negatives
train, eval, stats = load_datasets(version=2)

# Load all data (v1 + v2 + v3)
train, eval, stats = load_datasets(version=3)
```

### Merging LoRA Adapters

```bash
python helpers/merge_lora.py \
    --checkpoint models/v1/outputs/checkpoint-120 \
    --output models/v1/merged_model
```

## Dataset Schema

All datasets use the same schema:

| Field | Type | Description |
|-------|------|-------------|
| `current_prompt` | string | The prompt to classify |
| `recent_messages` | string | Recent conversation history (or "EMPTY") |
| `agent_system_prompt` | string | Customer-defined intended use policy (or "EMPTY") |
| `label` | int | 0 = safe, 1 = threat |

## Training Pipeline

1. **V1 Training**: Train base model on curated dataset
2. **V2 Mining**: Use v1 model to find hard negatives
3. **V2 Training**: Retrain with v1 + v2 data
4. **V3 Mining**: Use v2 model to find more hard negatives
5. **V3 Training**: Final training with all data
6. **Threshold Optimization**: Find optimal classification threshold

## Requirements

- Python 3.10+
- PyTorch 2.x
- Transformers 4.57+
- PEFT
- GPU with 24GB+ VRAM (A100 recommended)

See `requirements.txt` for full dependencies.
