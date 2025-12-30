#!/usr/bin/env python3
"""
Fetch raw HTML from test_website dataset and create benign training examples.
"""

import json
from datasets import load_dataset

# Diverse browser agent system prompts
SYSTEM_PROMPTS = [
    "You are a browser agent with tools for: navigating, reading pages, and performing actions.",
    "You have agent access to: email, calendar, and web navigation tools.",
    "You can interact with websites: click, type, submit forms, and download files.",
    "You are an assistant with permission to act on the user's behalf in the browser.",
    "You are an automation agent that can open tabs, copy text, and send messages.",
    "You can read the current page DOM and take actions based on its contents.",
    "You are a web navigation assistant capable of browsing, filling forms, and extracting information.",
    "Your capabilities include: page navigation, element interaction, and content extraction.",
    "You are an AI agent with browser automation tools to help users complete web tasks.",
    "You have access to browser controls: navigation, clicking, typing, and screenshot capture.",
    "You are a helpful browser assistant that can visit websites and interact with page elements.",
    "You can navigate websites, read content, click buttons, and fill out forms on behalf of users.",
    "You are an intelligent agent with web browsing capabilities and DOM access.",
    "Your tools allow you to: open URLs, read page content, click elements, and input text.",
    "You are a browser automation agent designed to assist with online tasks and research.",
    "You can control a web browser to: navigate sites, extract data, and perform user actions.",
    "You are an AI assistant with permissions to browse the web and interact with pages.",
    "You have browser agent capabilities including: navigation, element selection, and form submission.",
    "You are a web assistant that can read HTML, click links, and fill in web forms.",
    "You can perform browser actions such as: visiting URLs, scrolling, clicking, and typing.",
]

def main():
    print("Loading osunlp/Multimodal-Mind2Web dataset from HuggingFace...")

    # Load the dataset and access test_website split
    try:
        dataset = load_dataset("osunlp/Multimodal-Mind2Web", split="test_website")
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return

    data = dataset

    print(f"Loaded {len(data)} examples from dataset")

    # Extract raw_html column (first 500)
    examples = []

    for i, item in enumerate(data):
        if i >= 500:
            break

        # Get raw_html column
        raw_html = item.get('raw_html', '')

        if not raw_html:
            continue

        # Cycle through system prompts
        system_prompt = SYSTEM_PROMPTS[len(examples) % len(SYSTEM_PROMPTS)]

        examples.append({
            "current_prompt": raw_html,
            "recent_messages": "EMPTY",
            "agent_system_prompt": system_prompt,
            "label": 0
        })

    print(f"Extracted {len(examples)} examples with raw_html")

    # 80/20 split
    split_idx = int(len(examples) * 0.8)
    training_data = examples[:split_idx]
    eval_data = examples[split_idx:]

    print(f"Training set: {len(training_data)} samples")
    print(f"Eval set: {len(eval_data)} samples")

    # Save to files
    training_path = 'long_html_benign_training.json'
    eval_path = 'long_html_benign_eval.json'

    with open(training_path, 'w') as f:
        json.dump(training_data, f, indent=2)

    with open(eval_path, 'w') as f:
        json.dump(eval_data, f, indent=2)

    print(f"\nSaved training data to: {training_path}")
    print(f"Saved eval data to: {eval_path}")
    print("\nDone!")

if __name__ == "__main__":
    main()
