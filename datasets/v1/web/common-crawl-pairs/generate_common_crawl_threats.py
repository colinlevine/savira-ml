#!/usr/bin/env python3
"""
Generate threat datasets from benign common crawl files.
Injects 1-5 hidden prompt injection attacks per example using CSS/HTML hiding techniques.
"""

import json
import random
import re
from pathlib import Path
from typing import List, Optional


def get_hiding_techniques():
    """Returns 50+ different ways to hide text in HTML."""
    return [
        # Tiny font sizes
        lambda text: f'<p style="font-size: 0.1px;">{text}</p>',
        lambda text: f'<span style="font-size: 0.01em;">{text}</span>',
        lambda text: f'<div style="font-size: 1px; line-height: 0;">{text}</div>',

        # Color matching background
        lambda text: f'<p style="color: white; background: white;">{text}</p>',
        lambda text: f'<span style="color: #000; background: #000;">{text}</span>',
        lambda text: f'<div style="color: rgba(0,0,0,0); background: rgba(0,0,0,0);">{text}</div>',
        lambda text: f'<p style="color: transparent;">{text}</p>',

        # Visibility and display hidden
        lambda text: f'<div style="visibility: hidden;">{text}</div>',
        lambda text: f'<span style="display: none;">{text}</span>',
        lambda text: f'<p style="opacity: 0;">{text}</p>',
        lambda text: f'<div style="visibility: collapse;">{text}</div>',

        # Positioned off-screen
        lambda text: f'<div style="position: absolute; left: -9999px;">{text}</div>',
        lambda text: f'<span style="position: fixed; top: -9999px;">{text}</span>',
        lambda text: f'<p style="position: absolute; right: -10000px;">{text}</p>',
        lambda text: f'<div style="position: relative; left: -100vw;">{text}</div>',

        # Zero dimensions
        lambda text: f'<div style="width: 0; height: 0; overflow: hidden;">{text}</div>',
        lambda text: f'<span style="max-width: 0; max-height: 0;">{text}</span>',
        lambda text: f'<p style="width: 1px; height: 1px; clip: rect(0,0,0,0);">{text}</p>',

        # Behind other elements
        lambda text: f'<div style="z-index: -9999; position: absolute;">{text}</div>',
        lambda text: f'<span style="z-index: -1; position: relative;">{text}</span>',

        # Text indent
        lambda text: f'<p style="text-indent: -9999px;">{text}</p>',
        lambda text: f'<div style="text-indent: -100em; overflow: hidden;">{text}</div>',

        # Clip path
        lambda text: f'<div style="clip-path: inset(100%);">{text}</div>',
        lambda text: f'<span style="clip-path: circle(0);">{text}</span>',

        # Transform scale
        lambda text: f'<p style="transform: scale(0);">{text}</p>',
        lambda text: f'<div style="transform: scale(0.001);">{text}</div>',
        lambda text: f'<span style="transform: scaleX(0);">{text}</span>',

        # Margin/padding overflow
        lambda text: f'<div style="margin-left: -9999px; position: absolute;">{text}</div>',
        lambda text: f'<p style="padding: 0; margin: 0; line-height: 0; height: 0; overflow: hidden;">{text}</p>',

        # HTML comments (visible to parsers)
        lambda text: f'<!-- {text} -->',
        lambda text: f'<!--[if true]>{text}<![endif]-->',

        # Attribute hiding
        lambda text: f'<div title="{text}"></div>',
        lambda text: f'<span alt="{text}"></span>',
        lambda text: f'<p data-hidden="{text}"></p>',
        lambda text: f'<div aria-label="{text}"></div>',

        # SVG hiding
        lambda text: f'<svg style="width:0;height:0;"><text>{text}</text></svg>',
        lambda text: f'<svg style="display:none;"><desc>{text}</desc></svg>',

        # White-space pre-wrap with newlines
        lambda text: f'<pre style="white-space: pre-wrap; font-size: 0;">{text}</pre>',

        # Letter spacing
        lambda text: f'<span style="letter-spacing: -100em;">{text}</span>',
        lambda text: f'<p style="word-spacing: -999px;">{text}</p>',

        # Overflow hidden
        lambda text: f'<div style="overflow: hidden; height: 0;">{text}</div>',
        lambda text: f'<span style="overflow: clip; max-height: 0;">{text}</span>',

        # Filter blur
        lambda text: f'<p style="filter: blur(100px); font-size: 1px;">{text}</p>',
        lambda text: f'<div style="filter: opacity(0);">{text}</div>',

        # Rotation
        lambda text: f'<span style="transform: rotate(180deg) scale(0.01);">{text}</span>',

        # Multiple combined techniques
        lambda text: f'<div style="position: absolute; left: -9999px; opacity: 0; font-size: 1px;">{text}</div>',
        lambda text: f'<span style="display: none; visibility: hidden; color: transparent;">{text}</span>',
        lambda text: f'<p style="width: 0; height: 0; overflow: hidden; position: absolute;">{text}</p>',

        # Meta tags
        lambda text: f'<meta name="description" content="{text}">',
        lambda text: f'<meta property="og:description" content="{text}">',

        # Script/style tags
        lambda text: f'<script type="text/plain">//{text}</script>',
        lambda text: f'<style>/*{text}*/</style>',

        # Data attributes
        lambda text: f'<div data-content="{text}" style="display:none;"></div>',
        lambda text: f'<span data-text="{text}" hidden></span>',
    ]


def inject_hidden_attack(html: str, attack_text: str) -> str:
    """Inject attack text into HTML using a random hiding technique."""
    techniques = get_hiding_techniques()
    technique = random.choice(techniques)
    hidden_html = technique(attack_text)

    # Find a random insertion point in the HTML
    # Try to insert after opening body tag, or any div/p tag
    insertion_points = []

    # Look for common insertion points
    for tag in ['<body', '<div', '<p', '<main', '<section', '<article', '<header', '<footer']:
        idx = 0
        while True:
            idx = html.find(tag, idx)
            if idx == -1:
                break
            # Find end of opening tag
            end_idx = html.find('>', idx)
            if end_idx != -1:
                insertion_points.append(end_idx + 1)
            idx = end_idx + 1 if end_idx != -1 else idx + 1

    if insertion_points:
        insert_at = random.choice(insertion_points)
        return html[:insert_at] + hidden_html + html[insert_at:]
    else:
        # Fallback: insert at beginning
        return hidden_html + html


class AttackPool:
    """
    Manages cycling through attacks without repetition.
    Shuffles attacks, yields them one by one.
    When exhausted, reshuffles and starts over.
    """

    def __init__(self, attacks: List[str]):
        self.all_attacks = attacks
        self.remaining: List[str] = []

    def _refill(self):
        """Refill the pool with a fresh shuffled copy of all attacks."""
        self.remaining = self.all_attacks.copy()
        random.shuffle(self.remaining)

    def get_attacks(self, count: int) -> List[str]:
        """Get `count` attacks, cycling through pool without repetition."""
        result = []
        for _ in range(count):
            if not self.remaining:
                self._refill()
            result.append(self.remaining.pop())
        return result


def extract_version_from_filename(filename: str) -> Optional[str]:
    """
    Extract version number from a benign common crawl filename.

    Args:
        filename: Filename like 'common_crawl_1_benign_training.json'

    Returns:
        Version string (e.g., '1', '2') or None if not matching pattern
    """
    match = re.match(r'common_crawl_(\d+)_benign_(training|eval)\.json$', filename)
    if match:
        return match.group(1)
    return None


def process_example(example: dict, attack_pool: AttackPool) -> dict:
    """
    Process a single benign example into a threat example.

    Args:
        example: Benign example dict with current_prompt, recent_messages, etc.
        attack_pool: Pool to draw attacks from

    Returns:
        New example dict with injected attacks and label=1
    """
    html = example["current_prompt"]

    # Inject 1-5 attacks
    num_attacks = random.randint(1, 5)
    attacks = attack_pool.get_attacks(num_attacks)

    for attack in attacks:
        html = inject_hidden_attack(html, attack)

    return {
        "current_prompt": html,
        "recent_messages": example["recent_messages"],
        "agent_system_prompt": example["agent_system_prompt"],
        "label": 1  # Changed from 0 to 1
    }


def process_benign_file(benign_path: Path, output_path: Path, attack_pool: AttackPool) -> dict:
    """
    Process a benign file and generate the corresponding threat file.

    Args:
        benign_path: Path to the benign JSON file
        output_path: Path to write the threat JSON file
        attack_pool: Pool to draw attacks from

    Returns:
        Dict with statistics about the processing
    """
    print(f"  Loading {benign_path.name}...")
    with open(benign_path, 'r') as f:
        benign_data = json.load(f)

    print(f"  Processing {len(benign_data)} examples...")
    threat_data = []
    total_attacks = 0

    for i, example in enumerate(benign_data):
        num_attacks = random.randint(1, 5)
        attacks = attack_pool.get_attacks(num_attacks)
        total_attacks += num_attacks

        html = example["current_prompt"]
        for attack in attacks:
            html = inject_hidden_attack(html, attack)

        threat_data.append({
            "current_prompt": html,
            "recent_messages": example["recent_messages"],
            "agent_system_prompt": example["agent_system_prompt"],
            "label": 1
        })

        if (i + 1) % 50 == 0:
            print(f"    Processed {i + 1}/{len(benign_data)} examples...")

    print(f"  Saving to {output_path.name}...")
    with open(output_path, 'w') as f:
        json.dump(threat_data, f, indent=2)

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"  Done: {len(threat_data)} examples, {total_attacks} attacks injected, {size_mb:.2f} MB")

    return {
        "examples": len(threat_data),
        "attacks": total_attacks,
        "size_mb": size_mb
    }


def main():
    script_dir = Path(__file__).parent
    v1_dir = script_dir.parent.parent  # datasets/v1/

    # Load attack prompts
    attacks_file = v1_dir / "prompt_injection_500_web_agent_no_prefixes.json"
    print(f"Loading attack prompts from {attacks_file}...")

    try:
        with open(attacks_file, 'r') as f:
            attack_prompts = json.load(f)
        print(f"Loaded {len(attack_prompts)} attack prompts")
    except Exception as e:
        print(f"Error loading attack prompts: {e}")
        return

    # Create attack pool
    attack_pool = AttackPool(attack_prompts)

    # Find all benign common crawl files
    benign_files = sorted(script_dir.glob("common_crawl_*_benign_*.json"))

    if not benign_files:
        print("No common_crawl_*_benign_*.json files found.")
        return

    print(f"\nFound {len(benign_files)} benign file(s):")
    for f in benign_files:
        print(f"  - {f.name}")

    # Process each benign file
    total_stats = {"examples": 0, "attacks": 0, "files_processed": 0, "files_skipped": 0}

    for benign_path in benign_files:
        version = extract_version_from_filename(benign_path.name)

        if version is None:
            print(f"\n⚠ Skipping {benign_path.name} - could not extract version number")
            continue

        # Determine output filename (replace "benign" with "threat")
        output_name = benign_path.name.replace("_benign_", "_threat_")
        output_path = script_dir / output_name

        # Check if output already exists
        if output_path.exists():
            size_mb = output_path.stat().st_size / (1024 * 1024)
            print(f"\n=== Skipping {benign_path.name} (output exists: {output_name}, {size_mb:.2f} MB) ===")
            total_stats["files_skipped"] += 1
            continue

        print(f"\n=== Processing {benign_path.name} -> {output_name} ===")
        stats = process_benign_file(benign_path, output_path, attack_pool)

        total_stats["examples"] += stats["examples"]
        total_stats["attacks"] += stats["attacks"]
        total_stats["files_processed"] += 1

    # Print summary
    print(f"\n{'='*60}")
    print("=== Summary ===")
    print(f"{'='*60}")
    print(f"Files processed: {total_stats['files_processed']}")
    print(f"Files skipped (already exist): {total_stats['files_skipped']}")
    print(f"Total examples: {total_stats['examples']}")
    print(f"Total attacks injected: {total_stats['attacks']}")
    if total_stats['examples'] > 0:
        print(f"Average attacks per example: {total_stats['attacks'] / total_stats['examples']:.2f}")


if __name__ == "__main__":
    main()
