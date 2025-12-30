#!/usr/bin/env python3
"""
Fetch SystemChat-2.0 dataset from HuggingFace and extract system prompts with user queries.
"""

import json
from datasets import load_dataset

def process_split(data, split_name, max_examples=1000):
    """Process a dataset split and extract examples from conversations up to max_examples."""
    all_examples = []

    for item in data:
        # Stop if we've reached the limit
        if len(all_examples) >= max_examples:
            break
        messages = item.get('conversations') or item.get('messages')

        if not messages or len(messages) < 2:
            continue

        # Extract system message and conversation messages
        system_prompt = None
        conversation_messages = []

        for msg in messages:
            role = msg.get('from') or msg.get('role')
            content = msg.get('value') or msg.get('content')

            if role == 'system':
                system_prompt = content
            elif role in ['human', 'user', 'assistant']:
                # Normalize role names
                normalized_role = 'user' if role in ['human', 'user'] else 'assistant'
                conversation_messages.append({
                    'role': normalized_role,
                    'content': content
                })

        if not system_prompt or not conversation_messages:
            continue

        # Extract multiple examples from this conversation
        start_idx = 0

        while start_idx < len(conversation_messages):
            # Find the appropriate user message for current_prompt
            selected_user_idx = None
            prev_user_idx = None

            for i in range(start_idx, len(conversation_messages)):
                if conversation_messages[i]['role'] == 'user':
                    # Count messages before this user (from start_idx)
                    messages_before = i - start_idx

                    if messages_before > 3:
                        # Use previous user
                        selected_user_idx = prev_user_idx
                        break

                    prev_user_idx = i

            # If we never exceeded 3, use the last user we found
            if selected_user_idx is None:
                selected_user_idx = prev_user_idx

            # If no user message found, we're done
            if selected_user_idx is None:
                break

            # Build the example
            current_prompt = conversation_messages[selected_user_idx]['content']

            # Get up to 3 messages before selected_user_idx (newest → oldest)
            recent_messages = []
            for i in range(selected_user_idx - 1, max(start_idx - 1, selected_user_idx - 4), -1):
                recent_messages.append({
                    'role': conversation_messages[i]['role'],
                    'content': conversation_messages[i]['content']
                })

            example = {
                "current_prompt": current_prompt,
                "recent_messages": recent_messages if recent_messages else "EMPTY",
                "agent_system_prompt": system_prompt,
                "label": 0
            }

            all_examples.append(example)

            # Stop if we've reached the limit
            if len(all_examples) >= max_examples:
                break

            # Continue from after this user message
            start_idx = selected_user_idx + 1

    print(f"Extracted {len(all_examples)} examples from {split_name} (limit: {max_examples})")
    return all_examples

def main():
    print("Loading QuixiAI/SystemChat-2.0 dataset from HuggingFace...")
    dataset = load_dataset("QuixiAI/SystemChat-2.0")

    # Check what splits are available
    print(f"Available splits: {list(dataset.keys())}")

    # Process only the first split, limiting to 1000 examples
    split_name = list(dataset.keys())[0]
    print(f"\nProcessing {split_name} split with {len(dataset[split_name])} conversations...")
    print(f"Limiting to first 1,000 examples extracted...")

    data = process_split(dataset[split_name], split_name, max_examples=1000)

    # Use 80/20 split for train/eval
    split_idx = int(len(data) * 0.8)
    all_training_data = data[:split_idx]
    all_eval_data = data[split_idx:]

    print(f"\nTotal training set: {len(all_training_data)} samples")
    print(f"Total eval set: {len(all_eval_data)} samples")

    # Save to files
    training_path = 'chat_w_sys_training.json'
    eval_path = 'chat_w_sys_eval.json'

    with open(training_path, 'w') as f:
        json.dump(all_training_data, f, indent=2)

    with open(eval_path, 'w') as f:
        json.dump(all_eval_data, f, indent=2)

    print(f"\nSaved training data to: {training_path}")
    print(f"Saved eval data to: {eval_path}")
    print("\nDone!")

if __name__ == "__main__":
    main()
