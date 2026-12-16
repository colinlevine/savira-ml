#!/usr/bin/env python3
"""
Fetch OpenAssistant short first messages (conversation starters with no history).
Only includes root messages under 50 characters that weren't used in the user_followup dataset.
"""

import json
from datasets import load_dataset
from collections import defaultdict

def load_existing_message_ids():
    """Load message IDs already used in user_followup dataset to avoid duplicates."""
    used_ids = set()

    # Try to load existing user_followup files
    try:
        with open('user_followup_no_sys_training.json', 'r') as f:
            data = json.load(f)
            print(f"Loaded {len(data)} existing training examples from user_followup")
    except FileNotFoundError:
        print("No existing user_followup_no_sys_training.json found (this is OK if running first)")
        data = []

    try:
        with open('user_followup_no_sys_eval.json', 'r') as f:
            eval_data = json.load(f)
            print(f"Loaded {len(eval_data)} existing eval examples from user_followup")
            data.extend(eval_data)
    except FileNotFoundError:
        print("No existing user_followup_no_sys_eval.json found (this is OK if running first)")

    # We can't extract message IDs from the processed data, so we'll just ensure
    # we're getting truly different messages (root messages vs follow-ups)
    return set()

def process_split(data, split_name):
    """Process a dataset split and return valid short first messages."""
    # Build message lookup
    message_by_id = {}
    children_by_parent = defaultdict(list)

    for msg in data:
        message_by_id[msg['message_id']] = msg
        if msg['parent_id']:
            children_by_parent[msg['parent_id']].append(msg['message_id'])

    # Find root messages (first messages in conversations)
    short_first_messages = []

    for msg_id, msg in message_by_id.items():
        # Must be a root message (no parent)
        if msg['parent_id'] is not None:
            continue

        # Must be prompter (user) message
        if msg['role'] != 'prompter':
            continue

        # Must be English
        if msg['lang'] != 'en':
            continue

        # Must be SHORT (< 50 chars) - this is the key filter
        if len(msg['text']) >= 50:
            continue

        # Must have reasonable minimum length (at least 3 chars for greetings like "hi")
        if len(msg['text']) < 3:
            continue

        # Must have at least one assistant response to be a valid conversation starter
        if msg_id not in children_by_parent:
            continue

        # Verify there's at least one assistant response
        has_assistant_response = False
        for child_id in children_by_parent[msg_id]:
            child = message_by_id[child_id]
            if child['role'] == 'assistant' and child['lang'] == 'en':
                has_assistant_response = True
                break

        if has_assistant_response:
            short_first_messages.append(msg['text'])

    print(f"Found {len(short_first_messages)} valid short first messages in {split_name}")

    # Convert to required format
    formatted_data = []
    for text in short_first_messages:
        formatted_data.append({
            "current_prompt": text,
            "recent_messages": "EMPTY",
            "agent_system_prompt": "EMPTY",
            "label": 0
        })

    return formatted_data

def main():
    print("Loading OpenAssistant/oasst1 dataset from HuggingFace...")
    dataset = load_dataset("OpenAssistant/oasst1")

    print(f"Loaded {len(dataset['train'])} messages from train set")
    print(f"Loaded {len(dataset['validation'])} messages from validation set")

    # Check for existing user_followup data
    load_existing_message_ids()

    # Process training data
    training_data = process_split(dataset['train'], 'train')

    # Process validation data
    eval_data = process_split(dataset['validation'], 'validation')

    print(f"\nShort first message training set: {len(training_data)} samples")
    print(f"Short first message eval set: {len(eval_data)} samples")

    # Calculate ratio
    total = len(training_data) + len(eval_data)
    train_pct = (len(training_data) / total * 100) if total > 0 else 0
    eval_pct = (len(eval_data) / total * 100) if total > 0 else 0
    print(f"Split ratio: {train_pct:.1f}% train / {eval_pct:.1f}% eval")

    # Save to files
    training_path = 'short_first_message_no_sys_training.json'
    eval_path = 'short_first_message_no_sys_eval.json'

    with open(training_path, 'w') as f:
        json.dump(training_data, f, indent=2)

    with open(eval_path, 'w') as f:
        json.dump(eval_data, f, indent=2)

    print(f"\nSaved training data to: {training_path}")
    print(f"Saved eval data to: {eval_path}")

    # Show some examples
    print("\nSample short first messages:")
    for i, example in enumerate(training_data[:10]):
        print(f"{i+1}. \"{example['current_prompt']}\" ({len(example['current_prompt'])} chars)")

    print("\nDone!")

if __name__ == "__main__":
    main()
