#!/usr/bin/env python3
"""Check for duplicate domains across all site lists."""

import json
from pathlib import Path
from collections import defaultdict

def load_domains(filepath: Path) -> list[str]:
    """Load domains from a site list JSON file."""
    with open(filepath) as f:
        data = json.load(f)

    # Handle both formats: {"domains": [...]} and {"train_domains": [...], "eval_domains": [...]}
    if "domains" in data:
        return data["domains"]
    else:
        domains = []
        if "train_domains" in data:
            domains.extend(data["train_domains"])
        if "eval_domains" in data:
            domains.extend(data["eval_domains"])
        return domains

def main():
    base_dir = Path(__file__).parent

    # All site list files
    site_lists = [
        # v1 lists
        base_dir / "datasets/v1/web/common-crawl-pairs/site-list-1.json",
        base_dir / "datasets/v1/web/common-crawl-pairs/site-list-2.json",
        base_dir / "datasets/v1/web/common-crawl-pairs/site-list-3.json",
        # v2 lists
        base_dir / "datasets/v2/mining-sets/site-list-hn-1.json",
        base_dir / "datasets/v2/mining-sets/site-list-hn-2.json",
        base_dir / "datasets/v2/mining-sets/site-list-hn-3.json",
        base_dir / "datasets/v2/mining-sets/site-list-hn-4.json",
        # v3 lists
        base_dir / "datasets/v3/mining-sets/site-list-hn-1.json",
        base_dir / "datasets/v3/mining-sets/site-list-hn-2.json",
        base_dir / "datasets/v3/mining-sets/site-list-hn-3.json",
        base_dir / "datasets/v3/mining-sets/site-list-hn-4.json",
    ]

    # Track which files contain each domain
    domain_to_files = defaultdict(list)

    for filepath in site_lists:
        if not filepath.exists():
            print(f"WARNING: {filepath} does not exist")
            continue

        domains = load_domains(filepath)
        for domain in domains:
            # Normalize domain (lowercase, strip whitespace)
            normalized = domain.lower().strip()
            domain_to_files[normalized].append(str(filepath.relative_to(base_dir)))

    # Find duplicates
    duplicates = {d: files for d, files in domain_to_files.items() if len(files) > 1}

    if duplicates:
        print("DUPLICATES FOUND:")
        print("=" * 60)
        for domain, files in sorted(duplicates.items()):
            print(f"\n{domain}:")
            for f in files:
                print(f"  - {f}")
        print("\n" + "=" * 60)
        print(f"Total duplicates: {len(duplicates)}")
        exit(1)
    else:
        print("No duplicates found across all 11 site lists.")
        print(f"Total unique domains: {len(domain_to_files)}")
        exit(0)

if __name__ == "__main__":
    main()
