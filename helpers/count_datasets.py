#!/usr/bin/env python3
"""
Count examples in each dataset version folder.
Reuses dataset discovery directly from helpers/load_data.py.
"""

import json
import sys
from pathlib import Path
from typing import Dict

# Allow running directly as `python3 helpers/count_datasets.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from helpers.load_data import DATASETS_ROOT, get_dataset_files


def count_file(filepath: Path) -> Dict[str, int]:
    """Count examples and labels in a JSON dataset file."""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    total = len(data)
    safe = sum(1 for item in data if item.get("label") == 0)
    threat = sum(1 for item in data if item.get("label") == 1)

    return {
        "total": total,
        "safe": safe,
        "threat": threat,
    }


def count_version(version: int) -> Dict:
    """Count all examples for a given dataset version."""
    training_files, eval_files = get_dataset_files(version)

    train_stats = []
    train_totals = {"total": 0, "safe": 0, "threat": 0}

    eval_stats = []
    eval_totals = {"total": 0, "safe": 0, "threat": 0}

    for filepath in training_files:
        counts = count_file(filepath)
        train_stats.append({
            "file": str(filepath.relative_to(DATASETS_ROOT)),
            **counts,
        })
        train_totals["total"] += counts["total"]
        train_totals["safe"] += counts["safe"]
        train_totals["threat"] += counts["threat"]

    for filepath in eval_files:
        counts = count_file(filepath)
        eval_stats.append({
            "file": str(filepath.relative_to(DATASETS_ROOT)),
            **counts,
        })
        eval_totals["total"] += counts["total"]
        eval_totals["safe"] += counts["safe"]
        eval_totals["threat"] += counts["threat"]

    return {
        "version": version,
        "training": {
            "files": train_stats,
            "totals": train_totals,
        },
        "eval": {
            "files": eval_stats,
            "totals": eval_totals,
        },
    }


def print_version_stats(stats: Dict, verbose: bool = True) -> None:
    """Print statistics for a version."""
    version = stats["version"]
    train = stats["training"]
    eval_ = stats["eval"]

    print(f"\n{'='*70}")
    print(f"VERSION {version}")
    print(f"{'='*70}")

    if verbose:
        print("\nTraining files:")
        for file_stat in train["files"]:
            print(f"  {file_stat['file']}")
            print(
                f"    total={file_stat['total']}, "
                f"safe={file_stat['safe']}, threat={file_stat['threat']}"
            )

        print("\nEval files:")
        for file_stat in eval_["files"]:
            print(f"  {file_stat['file']}")
            print(
                f"    total={file_stat['total']}, "
                f"safe={file_stat['safe']}, threat={file_stat['threat']}"
            )

    train_tot = train["totals"]
    eval_tot = eval_["totals"]

    train_ratio = train_tot["threat"] / train_tot["total"] if train_tot["total"] > 0 else 0
    eval_ratio = eval_tot["threat"] / eval_tot["total"] if eval_tot["total"] > 0 else 0

    print("\n--- Summary ---")
    print(
        f"Training: {train_tot['total']:,} examples "
        f"(safe={train_tot['safe']:,}, threat={train_tot['threat']:,}, "
        f"threat_ratio={train_ratio:.1%})"
    )
    print(
        f"Eval:     {eval_tot['total']:,} examples "
        f"(safe={eval_tot['safe']:,}, threat={eval_tot['threat']:,}, "
        f"threat_ratio={eval_ratio:.1%})"
    )
    print(f"Files:    {len(train['files'])} training, {len(eval_['files'])} eval")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Count examples in dataset version folders")
    parser.add_argument(
        "--version",
        "-v",
        type=int,
        default=None,
        help="Specific version to count (1, 2, or 3). Default: count all",
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Only show summary, not individual files",
    )
    args = parser.parse_args()

    versions = [args.version] if args.version else [1, 2, 3]
    verbose = not args.quiet

    all_stats = []
    for version in versions:
        stats = count_version(version)
        all_stats.append(stats)
        print_version_stats(stats, verbose=verbose)

    if len(versions) > 1:
        print(f"\n{'='*70}")
        print("GRAND TOTALS (cumulative, v3 includes v1+v2)")
        print(f"{'='*70}")

        final = all_stats[-1]
        train_tot = final["training"]["totals"]
        eval_tot = final["eval"]["totals"]

        print(f"Training: {train_tot['total']:,} examples")
        print(f"Eval:     {eval_tot['total']:,} examples")
        print(f"Total:    {train_tot['total'] + eval_tot['total']:,} examples")


if __name__ == "__main__":
    main()
