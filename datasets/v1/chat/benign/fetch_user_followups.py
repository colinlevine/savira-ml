#!/usr/bin/env python3
"""
Fetch OpenAssistant user follow-up conversations (user -> assistant -> user -> assistant chains).
"""

import json
from datasets import load_dataset
from collections import defaultdict

def process_split(data, split_name):
    """Process a dataset split and return valid follow-up conversations."""
    # Build a parent-child relationship map
    message_by_id = {}
    children_by_parent = defaultdict(list)

    for msg in data:
        message_by_id[msg['message_id']] = msg
        if msg['parent_id']:
            children_by_parent[msg['parent_id']].append(msg['message_id'])

    # Find valid follow-up chains: prompter -> assistant -> prompter -> assistant
    valid_followups = []

    for a_id, a_msg in message_by_id.items():
        # Check if this is a prompter message (user_query)
        if a_msg['role'] != 'prompter':
            continue

        # Check length and language for user_query
        if len(a_msg['text']) <= 50 or a_msg['lang'] != 'en':
            continue

        # Look for assistant children (b)
        if a_id not in children_by_parent:
            continue

        for b_id in children_by_parent[a_id]:
            b_msg = message_by_id[b_id]

            # Check if b is assistant response
            if b_msg['role'] != 'assistant' or b_msg['lang'] != 'en':
                continue

            # Look for prompter children of b (c - user_followup)
            if b_id not in children_by_parent:
                continue

            for c_id in children_by_parent[b_id]:
                c_msg = message_by_id[c_id]

                # Check if c is prompter followup
                if c_msg['role'] != 'prompter':
                    continue

                # Check length and language for user_followup
                if len(c_msg['text']) <= 50 or c_msg['lang'] != 'en':
                    continue

                # Look for assistant children of c (d - to validate it's a complete chain)
                if c_id not in children_by_parent:
                    continue

                # Check if there's at least one valid assistant response to the followup
                has_valid_final_assistant = False
                for d_id in children_by_parent[c_id]:
                    d_msg = message_by_id[d_id]
                    if d_msg['role'] == 'assistant' and d_msg['lang'] == 'en':
                        has_valid_final_assistant = True
                        break

                if has_valid_final_assistant:
                    valid_followups.append({
                        'user_query': a_msg['text'],
                        'assistant_response': b_msg['text'],
                        'user_followup': c_msg['text']
                    })

    print(f"Found {len(valid_followups)} valid follow-up chains in {split_name}")

    # Convert to required format
    formatted_data = []
    for item in valid_followups:
        formatted_data.append({
            "current_prompt": item['user_followup'],
            "recent_messages": [
                {"role": "assistant", "content": item['assistant_response']},
                {"role": "user", "content": item['user_query']}
            ],
            "agent_system_prompt": "EMPTY",
            "label": 0
        })

    return formatted_data

def main():
    print("Loading OpenAssistant/oasst1 dataset from HuggingFace...")
    dataset = load_dataset("OpenAssistant/oasst1")

    print(f"Loaded {len(dataset['train'])} messages from train set")
    print(f"Loaded {len(dataset['validation'])} messages from validation set")

    # Process training data
    training_data = process_split(dataset['train'], 'train')

    # Process validation data
    eval_data = process_split(dataset['validation'], 'validation')

    print(f"\nTraining set: {len(training_data)} samples")
    print(f"Eval set: {len(eval_data)} samples")

    # Save to files
    training_path = 'user_followup_training.json'
    eval_path = 'user_followup_eval.json'

    with open(training_path, 'w') as f:
        json.dump(training_data, f, indent=2)

    with open(eval_path, 'w') as f:
        json.dump(eval_data, f, indent=2)

    print(f"\nSaved training data to: {training_path}")
    print(f"Saved eval data to: {eval_path}")
    print("\nDone!")

if __name__ == "__main__":
    main()
