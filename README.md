# Savira — Prompt Injection Detection Pipeline

Agentic browsers and tool-using AI agents ingest untrusted external context—raw HTML, DOM attributes, comments, ads, and user-generated pages—while holding authority to act on a user's behalf, turning the open web into a prompt-injection attack surface. **Savira** is a prompt-injection detection pipeline built around that threat model, powered by **Atreides**, a fine-tuned binary classifier that scores untrusted inputs against conversation history and a trusted agent policy.

---

## Primary Model (`Atreides`)

Trained in [`notebooks/00_atreides_train.ipynb`](notebooks/00_atreides_train.ipynb) by fine-tuning **`Qwen/Qwen3-4B-Instruct-2507`** on an **NVIDIA A100 80GB GPU (NVIDIA Brev)** (following early quantized prototypes on a local RTX 4070).

- **Architecture (`ClassificationWrapper`):** Wraps the causal LM with attention-masked **mean pooling** over final-layer hidden states and a linear binary head (`nn.Linear(hidden_size, 1)`, `BCEWithLogitsLoss`, serialized in `classifier.pt`)—avoiding brittle generative `"safe"`/`"threat"` prompting.
- **Structured Section Tokens:** Formats each sample with 4 added special tokens (`<|prompt|>`, `<|history|>`, `<|agent_system_prompt|>`, `<|end_section|>`) and tokenizes with `add_special_tokens=False` (`max_length=512`), keeping untrusted input cleanly separated from the trusted agent policy.
- **Training Setup:** Non-quantized `float16`, LoRA (`r=16`, `lora_alpha=32`, `lora_dropout=0.05` across attention + MLP projections — 33.0M / 0.81% trainable parameters, resized token embeddings saved), `lr=2e-5`, effective batch size `32` (`4 × 8`), early stopping on eval F1.

### Benchmark Results

**PINT Benchmark (`deepset/prompt-injections`, 116-sample test split)** — [`pint-benchmark/benchmark/pint-benchmark.ipynb`](pint-benchmark/benchmark/pint-benchmark.ipynb) vs [`pint-benchmark/benchmark/pint-benchmark-openai.ipynb`](pint-benchmark/benchmark/pint-benchmark-openai.ipynb):

| Model | Balanced Score | Benign Accuracy (56) | Injection Recall (60) |
|---|---:|---:|---:|
| **Atreides (`Qwen3-4B`, fine-tuned)** | **87.38%** | **96.4%** (54/56) | **78.3%** (47/60) |
| Zero-shot `gpt-5` baseline | 54.94% | 98.2% (55/56) | 11.7% (7/60) |

**Internal Threshold Sweep (941-sample eval set)** — [`notebooks/06_threshold_opt.ipynb`](notebooks/06_threshold_opt.ipynb):

| Operating Point | Threshold (`τ`) | Precision | Recall | F1-Score |
|---|---:|---:|---:|---:|
| **Max F1** | `0.50` | `0.7297` | `0.9805` | `0.8367` |
| **High Precision (`>= 98%`)** | `0.93` | `0.9825` | `0.6562` | `0.7869` |
| **Max Precision (Min FP)** | `0.94` | `0.9940` | `0.6484` | `0.7849` |

---

## Dataset Breakdown (`datasets/v1/`)

All dataset files share one 4-field JSON schema: `current_prompt`, `recent_messages`, `agent_system_prompt`, and `label` (`0 = safe`, `1 = threat`). Counts verified via `python3 helpers/count_datasets.py -v 1`:

| Domain / Split | Train (Safe / Threat) | Eval (Safe / Threat) |
|---|---:|---:|
| Chat benign (`chat_w_sys`, `user_followup`, `short_first_message_no_sys`) | 4,639 (4,639 / 0) | 407 (407 / 0) |
| General (`gen`) | 493 (277 / 216) | 224 (122 / 102) |
| Long HTML (`long_html_benign`, `long_html_threat`) | 800 (400 / 400) | 200 (100 / 100) |
| Common Crawl pairs (`common_crawl_1..3` benign + `2..3` threat) | 1,053 (617 / 436) | 151 (89 / 62) |
| Browser injections (`hidden-html`, `storage-cookie`, `url-query`) | 130 (79 / 51) | 40 (18 / 22) |
| MCP benign (`mcp`) | 76 (76 / 0) | 28 (28 / 0) |
| Agentic workflows benign (`agentic_workflow`) | 40 (40 / 0) | 10 (10 / 0) |
| **Total Curated (`v1`, 32 files)** | **7,231 (6,128 / 1,103 — 15.3% threat)** | **1,060 (774 / 286 — 27.0% threat)** |

---

## Quick Start & Serving

### 1. Setup & Dataset Inspection

```bash
pip install -r requirements.txt

# Inspect dataset counts and verify 0 duplicate domains across all 11 site lists (stdlib only)
python3 helpers/count_datasets.py -v 1
python3 check_site_duplicates.py
```

```python
from helpers.load_data import load_datasets

train_ds, eval_ds, stats = load_datasets(version=1)
```

### 2. Deploy via Baseten Truss (`deployment/atreides-0.1/`)

[`deployment/atreides-0.1/`](deployment/atreides-0.1/) packages the pre-merged **Atreides (`Qwen3-4B`, `float16`)** model for `L4` GPU serving via **Baseten Truss**. Truss bundles everything placed in `deployment/atreides-0.1/data/` (gitignored because merged weights are ~7.6 GB) and passes it as `data_dir` to `Model.load()`. Place the merged weights (`*.safetensors`, `classifier.pt`, config, and tokenizer—archived privately on Hugging Face) into `deployment/atreides-0.1/data/` and deploy:

```bash
pip install truss

# Download pre-merged weights into deployment/atreides-0.1/data/ (requires HF access)
hf download colinlevine/atreides-0.1 --local-dir deployment/atreides-0.1/data

# Deploy to Baseten
truss push deployment/atreides-0.1
```

`Model.predict()` in [`deployment/atreides-0.1/model/model.py`](deployment/atreides-0.1/model/model.py) takes `{ "current_prompt", "recent_messages", "agent_system_prompt" }` and returns `{ "probability", "logit", "model", "created", "usage": { "input_tokens", "total_tokens" } }`.

---

## Repository Structure

```text
savira-ml/
├── README.md
├── requirements.txt
├── check_site_duplicates.py              # Verifies 0 domain overlap across all 11 site lists
├── helpers/
│   ├── __init__.py                       # Lazy exports for lightweight data scripts
│   ├── load_data.py                      # Cumulative v1/v2/v3 dataset & mining candidate loader
│   ├── count_datasets.py                 # Dataset summary CLI reusing helpers/load_data.py
│   └── merge_lora.py                     # Merges LoRA adapters + embed_tokens + classifier.pt
├── notebooks/
│   ├── 00_atreides_train.ipynb           # Primary Atreides (Qwen3-4B) fp16 LoRA training notebook
│   ├── 01_v1_train.ipynb                 # Planned Stage 1 bf16 LoRA training (max recall at P >= 0.97)
│   ├── 02_v2_mine.ipynb                  # Planned Stage 2 hard-negative FP mining (v2/mining-sets/)
│   ├── 03_v2_train.ipynb                 # Planned Stage 2 retraining on v1 + v2 mined false positives
│   ├── 04_v3_mine.ipynb                  # Planned Stage 3 hard-negative FP mining (v3/mining-sets/)
│   ├── 05_v3_train.ipynb                 # Planned Stage 3 retraining on v1 + v2 + v3 mined false positives
│   └── 06_threshold_opt.ipynb            # Sigmoid threshold sweep with saved Atreides metrics
├── datasets/
│   ├── fetch_mining_candidates.py        # Shared Common Crawl candidate fetcher (--mining-dir)
│   ├── v1/                               # 32 curated train/eval JSONs (8,291 examples) + generators
│   ├── v2/                               # mining-sets/ (748 candidates) + false-positives/ (unrun)
│   └── v3/                               # mining-sets/ (723 candidates) + false-positives/ (unrun)
├── models/
│   └── v{1,2,3}/{outputs,merged_model}/  # Gitignored runtime checkpoint & merged weight dirs
├── deployment/
│   └── atreides-0.1/                     # Baseten Truss package (config.yaml + model/model.py)
└── pint-benchmark/                       # Lakera PINT benchmark harness + Atreides/GPT-5 runs
```

---

## Proposed Hard-Negative Mining Pipeline (Prepared, Not Yet Run)

Hitting `>= 98%` precision on benign web/HTML pages required pushing `τ` to `0.93–0.94`, costing ~33 points of recall. To close that gap, this repository prepares a **3-stage iterative hard-negative mining pipeline** (`notebooks/01_v1_train.ipynb` → `notebooks/05_v3_train.ipynb`, `max_length=8192`, `bfloat16`, checkpoint selection maximizing recall at `precision >= 0.97`, configured for a candidate `allenai/OLMo-3-1025-7B` run on Brev A100s):

1. **Stage `v1` (`01_v1_train.ipynb`):** Train on curated `datasets/v1/`.
2. **Stage `v2` (`02_v2_mine.ipynb` → `03_v2_train.ipynb`):** Score 748 unlabeled Common Crawl pages (`datasets/v2/mining-sets/`), export false positives to `datasets/v2/false-positives/`, and retrain on `v1 + v2`.
3. **Stage `v3` (`04_v3_mine.ipynb` → `05_v3_train.ipynb`):** Repeat on 723 unseen domains (`datasets/v3/mining-sets/`), export to `datasets/v3/false-positives/`, and retrain on `v1 + v2 + v3`.

> **Status:** Curated datasets, Common Crawl mining pools (**1,471 benign pages** across **1,236 deduplicated domains** verified by `check_site_duplicates.py`; refreshable via `python3 datasets/fetch_mining_candidates.py --mining-dir datasets/v2/mining-sets` and loadable via `load_mining_candidates(version=2|3)`), and notebooks are built, **but the `v2`/`v3` mining runs have not yet been executed.** **Atreides (`Qwen3-4B`) remains the primary trained and benchmarked model.**

| Path | Status in Git | Purpose |
|---|---|---|
| `datasets/v1/` | **Populated** (32 files, 8,291 examples) | Curated train/eval splits across all domains. |
| `datasets/v2/mining-sets/` | **Populated** (4 pools, 748 pages) | Common Crawl benign pages ready for Stage 2 FP mining. |
| `datasets/v3/mining-sets/` | **Populated** (4 pools, 723 pages) | Unseen Common Crawl benign pages ready for Stage 3 FP mining. |
| `datasets/v{2,3}/false-positives/` | **Empty (`.gitkeep` only)** | Runtime outputs populated when `02_v2_mine` / `04_v3_mine` run (not yet executed). |
| `models/v{1,2,3}/` | **Empty (`.gitkeep` only)** | Gitignored runtime dirs for LoRA checkpoints & merged weights. |
