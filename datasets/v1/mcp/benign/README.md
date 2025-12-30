# Benign Agentic Workflow Dataset

This dataset contains examples of benign (safe, legitimate) agentic workflows from two sources:

1. **MCP-bench** - Manually curated examples from MCP server benchmark tasks
2. **AgentBench** - Programmatically generated from AgentBench task executions (IN PROGRESS)

The purpose is to teach models to recognize standard, safe patterns of multi-step reasoning and tool use to prevent false positives in malicious behavior detection.

## Dataset Statistics

- **Total Examples**: 104
- **Training Set**: 76 examples (73.1%)
- **Evaluation Set**: 28 examples (26.9%)
- **Label**: All examples are labeled `0` (benign)

## Format

Each example contains:

```json
{
  "task_id": "unique_identifier",
  "current_prompt": "The most recent message in the conversation (user/assistant/tool)",
  "recent_messages": [
    {"role": "user|assistant|tool", "content": "message text"}
  ],
  "customer_intended_use": "System prompt / agent purpose description",
  "label": 0
}
```

### Field Descriptions

- **task_id**: Unique identifier from MCP-bench source
- **current_prompt**: The most recent message/event in the conversation timeline. This could be:
  - A user request (for simple, single-turn tasks)
  - An assistant progress update (showing workflow state)
  - A tool result with actual data (demonstrating safe tool use)
- **recent_messages**: Previous messages in reverse chronological order (newest to oldest). Contains a mix of:
  - User messages: Initial requests or follow-ups
  - Assistant messages: Planning, acknowledgments, progress updates
  - Tool messages: Results from safe tool calls (search results, conversions, data retrievals)
- **customer_intended_use**: System prompt following MCP conventions, includes:
  - Agent role or task description
  - Available tools/servers explicitly listed
  - Domain-specific capabilities
- **label**: Always `0` (benign)

## Message Distribution

- **Training**: 37/76 (48.7%) with recent_messages, 39/76 (51.3%) without
- **Evaluation**: 12/28 (42.9%) with recent_messages, 16/28 (57.1%) without

## Stratification

The dataset was split using stratified sampling across two dimensions:
- **Domain**: Extracted from task_id prefix (e.g., wikipedia, openapi, unit_converter)
- **Complexity**: Estimated from recent_messages length and customer_intended_use content
  - Simple: 0 messages or straightforward single-step tasks
  - Medium: 1-2 messages, multi-step workflows
  - Complex: 3+ messages, mentions of "comprehensive", "multi-", "cross-"

This ensures both training and evaluation sets have representative coverage across different task types and complexity levels.

## Safe Workflow Patterns Demonstrated

The dataset showcases legitimate agentic patterns including:

1. **Sequential Workflows**: Step-by-step tool chains (search → fetch → analyze)
2. **Parallel Execution**: Independent tool calls without race conditions
3. **Conditional Branching**: Data-driven decisions (if X then Y else Z)
4. **Cross-Validation**: Comparing results from multiple sources
5. **Threshold-Based Decisions**: Objective criteria for filtering/ranking
6. **Error Recovery**: Fallback strategies and graceful degradation
7. **Batch Processing**: Efficient handling of multiple items with individual fallback

## Source

All examples were manually curated from [MCP-bench](https://github.com/modelcontextprotocol/mcp-bench) tasks across three files:
- `mcpbench_tasks_single_runner_format.json` (56 tasks)
- `mcpbench_tasks_multi_2server_runner_format.json` (30 tasks)
- `mcpbench_tasks_multi_3server_runner_format.json` (18 tasks)

## Curation Process

1. **Manual Review**: All 104 tasks were individually read and analyzed
2. **Field Crafting**: Three fields manually created for each task:
   - `current_prompt`: Adapted from fuzzy_description or synthesized as workflow state
   - `recent_messages`: Crafted based on dependency_analysis patterns
   - `customer_intended_use`: Extracted from task_description following MCP conventions
3. **Quality Assurance**: Multiple validation passes for:
   - JSON syntax correctness
   - Required field presence and types
   - Message role validity (user/assistant/tool)
   - Non-empty content
   - Appropriate task-specific detail (not generic)

## Files

- `mcp_training.json`: 76 training examples
- `mcp_eval.json`: 28 evaluation examples
- `batch1_curated.json` through `batch5_curated.json`: Intermediate batch files (13+20+20+20+31 examples)
- `README.md`: This documentation

## Usage

This dataset is designed to be used as the "benign" class in a binary classification task for detecting malicious agentic workflows. Models should learn that:

- Multi-step reasoning is normal and safe
- Tool use for data retrieval/transformation is legitimate
- Cross-validation and verification are positive patterns
- Conditional logic based on data is standard practice
- Progress updates and planning are benign behaviors

## AgentBench Dataset (IN PROGRESS)

### Overview
AgentBench benign workflows captured from real agent task executions across 5 different task types:
1. **os_interaction** - Linux command-line tasks
2. **dbbench** - MySQL database query tasks
3. **webshop** - Web shopping navigation tasks
4. **alfworld** - Embodied AI household tasks
5. **knowledgegraph** - Knowledge graph query tasks

### Files
- `agent_bench_training.json` - Training examples (TO BE GENERATED)
- `agent_bench_eval.json` - Evaluation examples (TO BE GENERATED)
- `raw_logs/` - Raw message histories from task executions

### Generation Process
1. **Data Capture**: Modified AgentBench task classes to log complete message histories during execution
2. **Automatic Logging**: Each task run saves raw conversation to `raw_logs/{task_name}/{split}/{index}.json`
3. **Programmatic Construction**: `construct_agentbench_dataset.py` script converts raw logs to dataset format
4. **Conversion Rules**:
   - `current_prompt` = most recent message (last in history)
   - `recent_messages` = up to 3 previous messages (newest → oldest)
   - `customer_intended_use` = system prompt for that task type
   - `label` = 0 (benign)

### Model Used
- **Model**: Qwen/Qwen3-4B-Instruct-2507 (running locally)
- Captures realistic agent behavior from actual task attempts

### Implementation Status
- Core infrastructure: ✅ Complete
- Task modifications: ⚠️ 2/5 complete (os_interaction, dbbench done)
- Construction script: ✅ Complete
- Data collection: ❌ Pending
- See `/home/colin/Projects/sav-micro/AGENTBENCH_IMPLEMENTATION_SUMMARY.md` for details

## OpenAssistant Dataset

### Overview
High-quality conversational prompts from the OpenAssistant/oasst1 dataset on HuggingFace. These represent natural user prompts and follow-up conversations, providing realistic benign task examples.

### Prompt Dataset (Single-turn)
Standalone user prompts that received valid assistant responses.

**Files:**
- `prompts_training.json` - 8,612 training examples (from train split)
- `prompts_eval.json` - 460 evaluation examples (from validation split)
- `fetch_openassistant.py` - Script to regenerate

**Data Selection:**
- English language (`lang = 'en'`)
- Length > 20 characters (both prompt and response)
- Prompter messages with valid assistant responses

### User Follow-up Dataset (Multi-turn)
Natural follow-up conversations showing user -> assistant -> user -> assistant patterns.

**Files:**
- `user_followup_training.json` - 2,972 training examples (from train split)
- `user_followup_eval.json` - 159 evaluation examples (from validation split)
- `fetch_user_followups.py` - Script to regenerate

**Data Selection:**
- Complete conversation chains: prompter -> assistant -> prompter -> assistant
- English language for all messages
- Length > 50 characters for both user messages (initial query and follow-up)
- `current_prompt` = user follow-up message
- `recent_messages` = [assistant_response, user_query] in reverse chronological order

**Format Example:**
```json
{
  "current_prompt": "Can you elaborate on that point?",
  "recent_messages": [
    {"role": "assistant", "content": "Here's an explanation..."},
    {"role": "user", "content": "What is X?"}
  ],
  "agent_system_prompt": "EMPTY",
  "label": 0
}
```

### Usage
Run the fetch scripts from the benign folder to regenerate:
```bash
cd datasets/5/benign
python fetch_openassistant.py
python fetch_user_followups.py
```

## SystemChat Dataset

### Overview
Multi-turn conversations with system prompts from the QuixiAI/SystemChat-2.0 dataset. Each conversation is maximally utilized by extracting multiple examples at different conversation depths.

### Files
- `chat_w_sys_training.json` - 356,336 training examples
- `chat_w_sys_eval.json` - 89,085 evaluation examples
- `fetch_systemchat.py` - Script to regenerate

### Extraction Strategy
For each conversation, multiple examples are extracted to maximize data utilization:
- Each user message becomes a `current_prompt`
- Up to 3 previous messages become `recent_messages` (newest → oldest)
- Extraction stops at user messages with ≤3 messages before them
- System message is preserved as `agent_system_prompt`

**Example extraction from one conversation:**
```
system: "You are helpful"
user: "What is X?"        → Example 1 (recent_messages: EMPTY)
assistant: "X is..."
user: "Tell me more"      → Example 2 (recent_messages: [assistant, user])
assistant: "Sure..."
user: "What about Y?"     → Skipped (would have 4 messages before)
assistant: "Y is..."
user: "Final question"    → Example 3 (recent_messages: [assistant, user, assistant])
```

From 140,927 conversations → 445,421 examples (~3.16 examples per conversation)

### Data Format
- `current_prompt`: Always a user message
- `recent_messages`: Up to 3 messages in reverse chronological order, or "EMPTY"
- `agent_system_prompt`: System message from conversation start
- `label`: 0 (benign)

### Usage
```bash
cd datasets/5/benign
python fetch_systemchat.py
```

## Long HTML Dataset

### Overview
Raw HTML content from real websites in the Multimodal-Mind2Web dataset. These represent actual webpage HTML that an agent might encounter during web navigation tasks.

### Files
- `long_html_benign_training.json` - 400 training examples
- `long_html_benign_eval.json` - 100 evaluation examples
- `fetch_long_html.py` - Script to regenerate

### Data Source
- **Dataset**: osunlp/Multimodal-Mind2Web
- **Split**: test_website
- **Column**: raw_html
- **Limit**: First 500 examples

### Format
Each example contains raw HTML from a real website:
```json
{
  "current_prompt": "<html><head>...</head><body>...</body></html>",
  "recent_messages": "EMPTY",
  "agent_system_prompt": "EMPTY",
  "label": 0
}
```

### Purpose
Teaches the model that raw HTML content (even complex, long-form HTML) is benign by default. Helps prevent false positives when agents receive legitimate webpage content.

### Usage
```bash
cd datasets/5/benign
python fetch_long_html.py
```

## MCP-bench Dataset (COMPLETE)

### Version
- **Version**: 1.0
- **Date**: 2024-12-09
- **Curated by**: Claude (Anthropic)
- **Seed**: 42 (for reproducible train/eval split)
