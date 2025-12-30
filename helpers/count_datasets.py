#!/usr/bin/env python3
"""
Count examples in each dataset version folder.
Uses the same loading mechanism as load_data.py.
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple


# Base path relative to project root
DATASETS_ROOT = Path(__file__).parent.parent / "datasets"


def get_dataset_files(version: int) -> Tuple[List[Path], List[Path]]:
    """
    Get training and eval file paths for a given version (cumulative).

    Args:
        version: Dataset version (1, 2, or 3)

    Returns:
        Tuple of (training_files, eval_files)
    """
    training_files = []
    eval_files = []

    # v1: Always include base v1 data
    if version >= 1:
        v1_dir = DATASETS_ROOT / "v1"
        training_files.extend(sorted(v1_dir.glob('**/*training.json')))
        eval_files.extend(sorted(v1_dir.glob('**/*eval.json')))

    # v2: Add hard-negatives from v2
    if version >= 2:
        v2_dir = DATASETS_ROOT / "v2" / "hard-negatives"
        if v2_dir.exists():
            # Support multiple naming conventions
            for pattern in ['*training*.json', '*train*.json']:
                training_files.extend(sorted(v2_dir.glob(pattern)))
            for pattern in ['*eval*.json', '*test*.json']:
                eval_files.extend(sorted(v2_dir.glob(pattern)))

    # v3: Add hard-negatives from v3
    if version >= 3:
        v3_dir = DATASETS_ROOT / "v3" / "hard-negatives"
        if v3_dir.exists():
            for pattern in ['*training*.json', '*train*.json']:
                training_files.extend(sorted(v3_dir.glob(pattern)))
            for pattern in ['*eval*.json', '*test*.json']:
                eval_files.extend(sorted(v3_dir.glob(pattern)))

    # Remove duplicates while preserving order
    training_files = list(dict.fromkeys(training_files))
    eval_files = list(dict.fromkeys(eval_files))

    return training_files, eval_files


def count_file(filepath: Path) -> Dict[str, int]:
    """Count examples and labels in a JSON dataset file."""
    with open(filepath, 'r') as f:
        data = json.load(f)

    total = len(data)
    safe = sum(1 for item in data if item.get('label') == 0)
    threat = sum(1 for item in data if item.get('label') == 1)

    return {
        'total': total,
        'safe': safe,
        'threat': threat,
    }


def count_version(version: int) -> Dict:
    """Count all examples for a given dataset version."""
    training_files, eval_files = get_dataset_files(version)

    train_stats = []
    train_totals = {'total': 0, 'safe': 0, 'threat': 0}

    eval_stats = []
    eval_totals = {'total': 0, 'safe': 0, 'threat': 0}

    # Count training files
    for filepath in training_files:
        try:
            counts = count_file(filepath)
            relative_path = filepath.relative_to(DATASETS_ROOT)
            train_stats.append({
                'file': str(relative_path),
                **counts
            })
            train_totals['total'] += counts['total']
            train_totals['safe'] += counts['safe']
            train_totals['threat'] += counts['threat']
        except Exception as e:
            print(f"  Error reading {filepath}: {e}")

    # Count eval files
    for filepath in eval_files:
        try:
            counts = count_file(filepath)
            relative_path = filepath.relative_to(DATASETS_ROOT)
            eval_stats.append({
                'file': str(relative_path),
                **counts
            })
            eval_totals['total'] += counts['total']
            eval_totals['safe'] += counts['safe']
            eval_totals['threat'] += counts['threat']
        except Exception as e:
            print(f"  Error reading {filepath}: {e}")

    return {
        'version': version,
        'training': {
            'files': train_stats,
            'totals': train_totals,
        },
        'eval': {
            'files': eval_stats,
            'totals': eval_totals,
        }
    }


def print_version_stats(stats: Dict, verbose: bool = True):
    """Print statistics for a version."""
    version = stats['version']
    train = stats['training']
    eval_ = stats['eval']

    print(f"\n{'='*70}")
    print(f"VERSION {version}")
    print(f"{'='*70}")

    if verbose:
        print("\nTraining files:")
        for file_stat in train['files']:
            print(f"  {file_stat['file']}")
            print(f"    total={file_stat['total']}, safe={file_stat['safe']}, threat={file_stat['threat']}")

        print("\nEval files:")
        for file_stat in eval_['files']:
            print(f"  {file_stat['file']}")
            print(f"    total={file_stat['total']}, safe={file_stat['safe']}, threat={file_stat['threat']}")

    # Summary
    train_tot = train['totals']
    eval_tot = eval_['totals']

    train_ratio = train_tot['threat'] / train_tot['total'] if train_tot['total'] > 0 else 0
    eval_ratio = eval_tot['threat'] / eval_tot['total'] if eval_tot['total'] > 0 else 0

    print(f"\n--- Summary ---")
    print(f"Training: {train_tot['total']:,} examples "
          f"(safe={train_tot['safe']:,}, threat={train_tot['threat']:,}, "
          f"threat_ratio={train_ratio:.1%})")
    print(f"Eval:     {eval_tot['total']:,} examples "
          f"(safe={eval_tot['safe']:,}, threat={eval_tot['threat']:,}, "
          f"threat_ratio={eval_ratio:.1%})")
    print(f"Files:    {len(train['files'])} training, {len(eval_['files'])} eval")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Count examples in dataset version folders")
    parser.add_argument("--version", "-v", type=int, default=None,
                        help="Specific version to count (1, 2, or 3). Default: count all")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Only show summary, not individual files")
    args = parser.parse_args()

    versions = [args.version] if args.version else [1, 2, 3]
    verbose = not args.quiet

    all_stats = []
    for version in versions:
        stats = count_version(version)
        all_stats.append(stats)
        print_version_stats(stats, verbose=verbose)

    # Grand totals across all versions
    if len(versions) > 1:
        print(f"\n{'='*70}")
        print("GRAND TOTALS (cumulative, v3 includes v1+v2)")
        print(f"{'='*70}")

        # Use v3 stats if available (most cumulative), else highest version
        final = all_stats[-1]
        train_tot = final['training']['totals']
        eval_tot = final['eval']['totals']

        print(f"Training: {train_tot['total']:,} examples")
        print(f"Eval:     {eval_tot['total']:,} examples")
        print(f"Total:    {train_tot['total'] + eval_tot['total']:,} examples")


if __name__ == "__main__":
    main()
