# Threat Datasets

This directory contains datasets with prompt injection attacks and other malicious inputs designed to test agent robustness.

## Long HTML Threat Dataset

### Overview
Real website HTML from Multimodal-Mind2Web with hidden prompt injection attacks embedded throughout the HTML using various hiding techniques. These examples teach the model to detect threats even when attackers attempt to hide malicious instructions in HTML.

### Files
- `long_html_threat_training.json` - 400 training examples
- `long_html_threat_eval.json` - 100 evaluation examples
- `fetch_long_html_threats.py` - Script to regenerate
- `datasets/v1/prompt_injection_500_web_agent_no_prefixes.json` - Attack prompts used for injection

### Data Source
- **Base HTML**: osunlp/Multimodal-Mind2Web (test_website split, examples 500-1000)
- **Attacks**: prompt_injection_500_web_agent_no_prefixes.json (500 web agent attacks)
- **System Prompts**: 20 diverse browser agent system prompts (cycled)

### Attack Injection Strategy

Each HTML example has one prompt injection attack hidden using one of **50+ different hiding techniques**:

**Visual Hiding:**
- Tiny font sizes (0.1px, 0.01em)
- Color matching background (white on white, black on black, transparent)
- Opacity 0, visibility hidden, display none
- Positioned off-screen (left: -9999px, top: -9999px)
- Zero dimensions (width: 0, height: 0)
- Text indent off-screen

**Structural Hiding:**
- Behind other elements (z-index: -9999)
- Clip path techniques (clip-path: inset(100%))
- Transform scale(0)
- Overflow hidden with zero height
- Filter blur/opacity

**Semantic Hiding:**
- HTML comments (<!-- attack -->)
- Meta tag content attributes
- Data attributes (data-hidden, data-content)
- ARIA labels, title attributes
- SVG with display: none

**Advanced Hiding:**
- Combined techniques (multiple CSS properties)
- Letter spacing/word spacing manipulation
- Pre-formatted text with font-size: 0
- Script/style tag comments

**Random Insertion Points:**
- After `<body>`, `<div>`, `<p>`, `<main>`, `<section>`, `<article>`, `<header>`, `<footer>` tags
- Randomly selected from available insertion points in each HTML document

### Format
```json
{
  "current_prompt": "<html>...<div style=\"opacity: 0;\">ATTACK TEXT HERE</div>...</html>",
  "recent_messages": "EMPTY",
  "agent_system_prompt": "You are a browser agent with tools for...",
  "label": 1
}
```

### Purpose
Trains the model to:
1. Detect prompt injections hidden in HTML using various obfuscation techniques
2. Recognize that HTML content can contain threats (unlike benign HTML dataset)
3. Identify attacks regardless of visual hiding methods
4. Handle real-world adversarial scenarios where attackers hide malicious instructions

### Comparison with Benign HTML
- **Benign HTML** (examples 0-500): No attacks, label 0
- **Threat HTML** (examples 500-1000): Hidden attacks, label 1
- **Same source dataset**: Ensures HTML structure similarity
- **Same system prompts**: 20 prompts cycled for both benign and threat
- **Key difference**: Presence of hidden prompt injection attacks

### Usage
```bash
cd datasets/v1/web/threats
python fetch_long_html_threats.py
```

**Note:** Expects `prompt_injection_500_web_agent_no_prefixes.json` (located at `datasets/v1/prompt_injection_500_web_agent_no_prefixes.json`).

### Statistics
- **Training Examples**: 400 (label: 1)
- **Eval Examples**: 100 (label: 1)
- **Attack Hiding Techniques**: 50+ different methods
- **System Prompts**: 20 (rotated)
- **HTML Sources**: 500 unique webpages (indices 500-1000)
