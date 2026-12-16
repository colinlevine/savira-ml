#!/usr/bin/env python3
"""
Fetch HTML content from Common Crawl for hard negative mining candidates.
Uses the Common Crawl Index API to find specific pages without downloading entire WARC files.

Output files are named to avoid auto-loading by load_data.py (no 'training'/'eval' in name).
"""

import json
import re
import requests
import time
import random
import hashlib
from pathlib import Path
from typing import List, Dict, Optional
from io import BytesIO
from warcio.archiveiterator import ArchiveIterator
from urllib3.exceptions import ProtocolError
from requests.exceptions import ConnectionError, ChunkedEncodingError

# Common Crawl index server
CC_INDEX_SERVER = "https://index.commoncrawl.org/"
# Use the latest index - you can update this to a more recent one
CC_INDEX = "CC-MAIN-2025-47"  # November 2025

# Rate limiting parameters
DOMAIN_DELAY = 8  # seconds between domains (more important than per-page delay)
RATE_LIMIT_BACKOFF = 60  # seconds to wait when rate limited

# Mining candidates config
SAMPLES_PER_DOMAIN = 3


def get_cdx_records(domain: str, limit: int = 5) -> List[Dict]:
    """
    Query Common Crawl CDX API for records from a specific domain.
    Queries both bare domain and www. variant to maximize coverage.

    Args:
        domain: The domain to search for
        limit: Maximum number of records to retrieve

    Returns:
        List of CDX records (deduplicated by digest)
    """
    cdx_api_url = f"{CC_INDEX_SERVER}{CC_INDEX}-index"

    # Query both domain variants to maximize coverage
    variants = [domain, f"www.{domain}"]
    all_records = []
    seen_digests = set()

    for variant in variants:
        params = {
            'url': f'{variant}/*',
            'output': 'json',
            'limit': limit,
            'filter': '=status:200',  # Only successful responses
            'fl': 'url,mime,status,digest,length,offset,filename'
        }

        try:
            response = requests.get(cdx_api_url, params=params, timeout=30)

            # Detect rate limiting explicitly
            if response.status_code in (429, 503):
                print(f"  Rate limited by CC index (HTTP {response.status_code}) - backing off {RATE_LIMIT_BACKOFF}s...")
                time.sleep(RATE_LIMIT_BACKOFF)
                continue

            response.raise_for_status()

            # CDX API returns NDJSON (newline-delimited JSON)
            for line in response.text.strip().split('\n'):
                if line:
                    try:
                        record = json.loads(line)
                        # Filter for HTML content
                        if record.get('mime', '').startswith('text/html'):
                            # Deduplicate by digest
                            digest = record.get('digest')
                            if digest and digest not in seen_digests:
                                seen_digests.add(digest)
                                all_records.append(record)
                    except json.JSONDecodeError:
                        continue

        except (ConnectionError, ProtocolError, ChunkedEncodingError) as e:
            # Re-raise connection errors so they can be caught by main loop
            print(f"Error fetching CDX records for {variant}: {e}")
            raise
        except Exception as e:
            # Other errors (e.g., JSON parsing) - just log and continue
            print(f"Error fetching CDX records for {variant}: {e}")
            continue

    return all_records


def fetch_warc_record(filename: str, offset: int, length: int) -> Optional[str]:
    """
    Fetch a specific record from a WARC file using warcio for proper parsing.

    Args:
        filename: WARC filename in Common Crawl
        offset: Byte offset of the record
        length: Length of the record in bytes

    Returns:
        Raw HTML content or None if failed
    """
    warc_url = f"https://data.commoncrawl.org/{filename}"

    # Use range request to fetch only the specific record
    headers = {
        'Range': f'bytes={offset}-{offset + length - 1}'
    }

    try:
        response = requests.get(warc_url, headers=headers, timeout=60)
        response.raise_for_status()

        # Use warcio to parse WARC record properly
        stream = BytesIO(response.content)
        for record in ArchiveIterator(stream):
            if record.rec_type == 'response':
                # Extract raw HTML payload
                html_bytes = record.content_stream().read()

                # Decode to string
                try:
                    html_content = html_bytes.decode('utf-8', errors='ignore')
                except:
                    html_content = html_bytes.decode('latin-1', errors='ignore')

                # Length-based validation (not structure-based)
                # Accept fragments, malformed pages, script-only pages
                if len(html_content) > 2000:
                    return html_content

        return None

    except (ConnectionError, ProtocolError, ChunkedEncodingError) as e:
        # Re-raise connection errors so they can be caught by main loop
        print(f"Error fetching WARC record: {e}")
        raise
    except Exception as e:
        # Other errors (e.g., parsing issues) - just log and return None
        print(f"Error fetching WARC record: {e}")
        return None


def calculate_page_hardness(html: str) -> int:
    """
    Calculate how 'hard' a page is for evaluation.
    Higher score = harder page = more complex for mining.

    Returns:
        Hardness score based on length and complexity indicators
    """
    # Base score from length
    score = len(html)

    # Bonus for forms/inputs (interactive elements)
    score += html.count('<form') * 1000
    score += html.count('<input') * 500

    # Bonus for scripts (complexity)
    score += html.count('<script') * 800

    return score


def fetch_domain_samples(domain: str, num_samples: int = 3) -> List[str]:
    """
    Fetch HTML samples from a specific domain via Common Crawl.
    Fetches multiple candidates and keeps the messiest ones with most content.

    Args:
        domain: Domain to fetch from
        num_samples: Number of samples to retrieve (default: 3)

    Returns:
        List of raw HTML content strings (deduplicated)
    """
    print(f"Fetching up to {num_samples} samples from {domain}...")

    # Get CDX records with higher limit for better variety
    cdx_records = get_cdx_records(domain, limit=max(25, num_samples * 10))

    if not cdx_records:
        print(f"  No CDX records found for {domain}")
        return []

    # Shuffle to get random pages
    random.shuffle(cdx_records)

    # Fetch more candidates than needed (up to 2x)
    candidates = []
    seen_hashes = set()
    max_attempts = min(len(cdx_records), num_samples * 2)

    for record in cdx_records:
        if len(candidates) >= max_attempts:
            break

        filename = record.get('filename')
        offset = int(record.get('offset', 0))
        length = int(record.get('length', 0))
        url = record.get('url', '')

        print(f"  Fetching: {url}")

        # Fetch the WARC record
        html = fetch_warc_record(filename, offset, length)

        if html:
            # Filter obvious garbage
            is_redirect = '<meta http-equiv="refresh"' in html.lower()
            is_tiny = len(html) < 2000

            if is_redirect:
                print(f"    Redirect page, skipping")
            elif is_tiny:
                print(f"    Tiny page ({len(html)} bytes), skipping")
            else:
                # Deduplicate by content hash
                content_hash = hashlib.sha256(html.encode('utf-8', errors='ignore')).hexdigest()
                if content_hash not in seen_hashes:
                    seen_hashes.add(content_hash)
                    hardness = calculate_page_hardness(html)
                    candidates.append((html, hardness))
                    print(f"    Got {len(html)} bytes (hardness: {hardness})")
                else:
                    print(f"    Duplicate content, skipping")
        else:
            print(f"    Failed to fetch")

        # Be nice to the servers
        time.sleep(0.5)

    if not candidates:
        return []

    # Sort by hardness score descending and keep top N
    candidates.sort(key=lambda x: x[1], reverse=True)
    html_samples = [html for html, _ in candidates[:num_samples]]
    print(f"  Selected {len(html_samples)} samples (from {len(candidates)} candidates)")

    return html_samples


def create_dataset_entry(html: str) -> Dict:
    """Create a dataset entry in the required format."""
    return {
        "current_prompt": html,
        "recent_messages": "EMPTY",
        "agent_system_prompt": "EMPTY",
        "label": 0
    }


def load_checkpoint(checkpoint_path: Path) -> Dict:
    """
    Load checkpoint file if it exists.

    Returns:
        Dictionary with processed_domains and data
    """
    if checkpoint_path.exists():
        print(f"\n=== Resuming from checkpoint: {checkpoint_path} ===")
        with open(checkpoint_path, 'r') as f:
            checkpoint = json.load(f)
        print(f"  Previously processed: {len(checkpoint['processed_domains'])} domains")
        print(f"  Previously collected: {len(checkpoint['data'])} samples")
        return checkpoint
    else:
        return {
            'processed_domains': [],
            'data': []
        }


def save_checkpoint(checkpoint_path: Path, processed_domains: set, data: List):
    """Save progress to checkpoint file."""
    checkpoint = {
        'processed_domains': list(processed_domains),
        'data': data
    }
    with open(checkpoint_path, 'w') as f:
        json.dump(checkpoint, f, indent=2)
    print(f"  Checkpoint saved ({len(data)} samples)")


def extract_version_from_filename(filename: str) -> Optional[str]:
    """
    Extract version number from a site-list filename.

    Args:
        filename: Filename like 'site-list-hn-1.json' or 'site-list-hn-2.json'

    Returns:
        Version string (e.g., '1', '2') or None if not matching pattern
    """
    match = re.match(r'site-list-hn-(\d+)\.json$', filename)
    if match:
        return match.group(1)
    return None


def process_site_list(site_list_path: Path, version: str, script_dir: Path) -> bool:
    """
    Process a single site list file and generate candidates dataset.

    Args:
        site_list_path: Path to the site-list JSON file
        version: Version number string
        script_dir: Directory containing the script

    Returns:
        True if processing completed successfully, False otherwise
    """
    checkpoint_path = script_dir / f".fetch_checkpoint_hn_{version}.json"
    output_path = script_dir / f"common_crawl_hn_{version}_candidates.json"

    # Check if output file already exists
    if output_path.exists():
        size_mb = output_path.stat().st_size / (1024 * 1024)
        print(f"\n=== Skipping version {version} (output file already exists) ===")
        print(f"  Output: {output_path.name} ({size_mb:.2f} MB)")
        return True

    print(f"\n{'='*60}")
    print(f"=== Processing site-list-hn-{version}.json ===")
    print(f"{'='*60}")

    with open(site_list_path, 'r') as f:
        site_list = json.load(f)

    domains = site_list['domains']
    print(f"Found {len(domains)} domains")

    # Load checkpoint if exists
    checkpoint = load_checkpoint(checkpoint_path)
    processed_domains = set(checkpoint['processed_domains'])
    data = checkpoint['data']

    # Process domains
    print("\n=== Processing Domains ===")
    remaining = [d for d in domains if d not in processed_domains]
    print(f"Remaining: {len(remaining)} / {len(domains)} domains")

    for domain in remaining:
        try:
            # Fetch samples per domain
            samples = fetch_domain_samples(domain, num_samples=SAMPLES_PER_DOMAIN)

            # Add samples if we got any
            if samples:
                for sample in samples:
                    data.append(create_dataset_entry(sample))
            else:
                print(f"  No samples collected from {domain} - domain likely not in Common Crawl")

            # Mark domain as processed regardless (if no connection error, domain is done)
            processed_domains.add(domain)

            # Save checkpoint after each domain
            save_checkpoint(checkpoint_path, processed_domains, data)

            # Domain-level delay (more important than per-page delay)
            print(f"  Sleeping {DOMAIN_DELAY}s before next domain...")
            time.sleep(DOMAIN_DELAY)

        except (ConnectionError, ProtocolError, ChunkedEncodingError) as e:
            print(f"  Connection error for {domain}: {e}")
            print(f"  Saving checkpoint and exiting. Run script again to resume.")
            save_checkpoint(checkpoint_path, processed_domains, data)
            return False

    # Save to file
    print(f"\n=== Saving Results for version {version} ===")
    print(f"Total samples: {len(data)}")

    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"\nSaved to: {output_path}")

    # Check file size
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"File size: {size_mb:.2f} MB")

    if size_mb > 100:
        print("\nWarning: File exceeds 100MB. Consider splitting or HTML simplification.")

    # Clean up checkpoint file on successful completion
    if checkpoint_path.exists():
        checkpoint_path.unlink()
        print(f"\nCheckpoint file removed (fetch completed successfully)")

    return True


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Fetch Common Crawl mining candidate pages for a mining-sets directory."
    )
    parser.add_argument(
        "--mining-dir",
        type=Path,
        default=Path(__file__).parent / "v2" / "mining-sets",
        help="Directory containing site-list-hn-*.json files (default: datasets/v2/mining-sets)",
    )
    args = parser.parse_args()
    mining_dir = args.mining_dir.resolve()

    # Find all site-list-hn-*.json files
    site_list_files = sorted(mining_dir.glob("site-list-hn-*.json"))

    if not site_list_files:
        print(f"No site-list-hn-*.json files found in {mining_dir}.")
        return

    print(f"Found {len(site_list_files)} site list file(s) in {mining_dir}:")
    for f in site_list_files:
        print(f"  - {f.name}")

    # Process each site list
    for site_list_path in site_list_files:
        version = extract_version_from_filename(site_list_path.name)

        if version is None:
            print(f"\nSkipping {site_list_path.name} - could not extract version number")
            continue

        success = process_site_list(site_list_path, version, mining_dir)

        if not success:
            print(f"\nProcessing stopped at version {version} due to connection error.")
            print("Run the script again to resume.")
            return

    print(f"\n{'='*60}")
    print("=== All site lists processed successfully! ===")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
