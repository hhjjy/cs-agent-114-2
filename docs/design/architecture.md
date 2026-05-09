# Architecture — Customer Service Agent

## Overview

A LangGraph state machine implementing the ReAct (Reason + Act) pattern. The
planner reasons about user intent, calls tools, and the verifier records an
audit verdict for each tool execution before the planner produces the final
response.

### Two views

**System view (full stack — UI, LLM, tools, DB, auth flow)**:

![System diagram](./architecture_detailed.png)

**Graph view (auto-generated from compiled LangGraph)**:

![Graph diagram](./architecture.png)

Both `.mmd` source files are committed alongside the PNGs — render at
https://mermaid.live if the PNGs go missing.

## Control flow

```
START → planner ──(no tool calls)──→ respond → END
              │
              └──(tool calls)──→ tools → memory_update → verifier → planner (loop)
```

The graph keeps looping `planner → tools → memory_update → verifier → planner`
until the planner emits a turn with no tool calls (i.e. it has enough
information to answer), which routes to `respond` and ends the turn.

This matches spec §2.2's required node sequence (User Input → Planner → Tool
Node → Memory Update → Verifier → Final Response).

## Nodes

### Planner
LLM (DeepSeek V4 Flash via OpenRouter) with all six tools bound. Each invocation
sees the full message history (via the LangGraph checkpointer) plus a system
prompt describing the agent's role, multi-step reasoning rules, and memory
guidance. Decides whether to call tools or answer directly.

### ToolNode
LangGraph's prebuilt node that executes any tool calls emitted by the planner.
Results are appended to `messages` as `ToolMessage` blocks. Tools that need
authorization (any tool taking `customer_id` or `order_id`) read the
authenticated `state.customer_id` via LangGraph's `InjectedState` and reject
LLM-supplied IDs that don't match the auth context.

### Memory Update
Sits between Tool Node and Verifier per spec §2.2. Inspects recent
`ToolMessage`s and tags `state.memory_updated = True` if a memory-affecting
tool was called (`write_customer_memory`, `read_customer_memory`, `refund`,
`complaint_logger`). Pure observation — does not change control flow.
Surfaces in the Streamlit reasoning trace as a 🧠 entry. Future iterations
could hook auto-LTM logging here (e.g. record every refund as a memory entry
without the LLM having to ask).

### Verifier
Inspects recent `ToolMessage`s. Sets `verifier_verdict` to `"fail"` (and a
human-readable `verifier_reason`) when a tool reports `found=false` or
`success=false`; otherwise sets `"pass"`. Observational only — does not change
control flow. The Streamlit reasoning panel renders the verdict so the demo
clearly shows when the agent rejected an invalid action.

### Respond
Phase 1 passthrough — the planner's last AIMessage is already the user-facing
response. Kept as a discrete node so future iterations (rewriting, redaction,
content filtering) have a clean place to live.

## State

```python
class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    customer_id: int | None              # AUTH BOUNDARY — set by orchestrator, not LLM
    last_order_id: int | None
    memory_updated: bool | None          # Memory Update node sets this
    memory_update_reason: str | None
    verifier_verdict: Literal["pass", "fail"] | None
    verifier_reason: str | None
```

`messages` is the canonical conversation log. The checkpointer persists it per
`thread_id`, giving short-term memory across turns.

`customer_id` is the **authentication boundary**: tools read it via
`InjectedState` and only act on data belonging to that customer. The LLM
cannot manipulate this field — it's set by Streamlit (from the sidebar
selector) or by the test harness before invoking the graph.

## Tools

| Tool | Purpose | SQL |
|---|---|---|
| `order_lookup(order_id)` | Retrieve order details | `SELECT … FROM orders WHERE order_id = ?` |
| `customer_profile(customer_id)` | Read customer info | `SELECT … FROM customers WHERE customer_id = ?` |
| `refund(order_id)` | Request refund (status precondition) | `UPDATE orders SET status='refund_requested' WHERE order_id = ? AND status IN ('delivered','shipped')` |
| `complaint_logger(customer_id, order_id, issue)` | File complaint | `INSERT INTO complaints …` |
| `read_customer_memory(customer_id)` | Read LTM | `SELECT mem_key, value FROM customer_memory WHERE customer_id = ?` |
| `write_customer_memory(customer_id, key, value)` | Write LTM | `INSERT INTO customer_memory …` |

Tools that mutate (refund, complaint_logger, write_customer_memory) all return
a structured `success` flag plus reason on failure, giving the planner enough
context to apologize or offer alternatives without escalating to a human.

## How intent recognition works

There is **no separate intent classifier**. Intent recognition and entity
extraction are both performed by the LLM in a single call, leveraging
OpenRouter's OpenAI-compatible **function calling** mechanism. Three layers
make this work:

### 1. Tool docstrings as intent hints

Each tool is defined as a Python function with the `@tool` decorator. LangChain
auto-converts the function signature + docstring into a JSON schema sent to
the LLM. The docstring's "Use this when…" sentence is the trigger condition.

```python
@tool
def order_lookup(order_id: int) -> dict:
    """Look up an order by its numeric order_id.

    Returns a dict with `found` (bool) and order fields if found.
    Use this whenever the user asks about an order's status, delivery,
    or any other order detail.
    """
    ...
```

This gets serialized to:

```json
{
  "name": "order_lookup",
  "description": "Look up an order by its numeric order_id...\nUse this whenever the user asks about an order's status, delivery, or any other order detail.",
  "parameters": {
    "type": "object",
    "properties": {"order_id": {"type": "integer"}},
    "required": ["order_id"]
  }
}
```

### 2. `bind_tools` injects the schemas every call

`make_planner_node` in `src/agent/nodes/planner.py` does:

```python
llm = get_llm().bind_tools(tools)
```

`bind_tools` ensures every subsequent `llm.invoke(messages)` request carries
all six tool schemas in the OpenAI `tools` array, with `tool_choice: "auto"`.

### 3. The LLM chooses + extracts in one shot

For the query "Where is my order 12345?" the LLM:

1. Reads the system prompt (role + reasoning rules)
2. Reads the user message
3. Scans tool descriptions, matches `order_lookup` ("…asks about an order's status…")
4. Extracts `order_id = 12345` from the natural-language number
5. Returns a structured `tool_calls` array

The output is the intent — not a string label like `intent: tracking`, but a
ready-to-execute call:

```json
{
  "tool_calls": [{
    "name": "order_lookup",
    "args": {"order_id": 12345}
  }]
}
```

### Reinforcement via system prompt

The `PLANNER_SYSTEM` prompt adds rules for edge cases the docstrings alone
don't cover:

- **Multi-step**: "If the user says 'refund X if delivered'… FIRST call
  order_lookup… THEN call refund only if the condition is met." (test 6)
- **Anaphora**: "If the user says 'cancel it' without specifying an order,
  use the most recent order_id from the conversation context." (test 7)
- **Memory cues**: "If the user uses words like 'again', check
  read_customer_memory…" (test 10)

These are the modern equivalent of NLU rules — written in English for the LLM
rather than as code.

### Why this beats a trained classifier

| Old NLU pipeline | This design |
|---|---|
| Train an intent classifier (refund / track / complain / …) | LLM reads docstrings |
| Train a slot extractor for `order_id`, etc. | JSON schema is the contract |
| Adding a new intent → retrain | Adding a tool → write a function |
| Needs labelled data | Zero training data |

Verification lives in `tests/test_01_intent_parsing.py`, which inspects the
emitted `tool_calls` directly — the objective evidence that intent and
entity extraction worked.

## Memory model

The agent has **two distinct memory systems** that operate on independent
axes — short-term memory is keyed by conversation, long-term memory is keyed
by customer.

### Short-term memory (STM) — LangGraph checkpointer

**Storage**: LangGraph `MemorySaver` (in-process). Snapshots the full
`AgentState` (including `messages`) after every node execution, indexed by
`thread_id` in the request config.

**How it accumulates**: `AgentState.messages` is annotated with the
`add_messages` reducer:

```python
messages: Annotated[list[BaseMessage], add_messages]
```

When the graph receives a new turn, the reducer **appends** new messages
rather than overwriting. Combined with the checkpointer, this gives the
planner the full conversation history for free on every invocation — no
manual context plumbing.

**Streamlit integration** (`app/streamlit_app.py`): each browser session
gets a fresh UUID as `thread_id`. The "Reset session" button generates a
new UUID, equivalent to starting a new conversation. The first turn sends
a `SystemMessage("The current customer_id is X.")` to seed customer
context; subsequent turns rely on the checkpointer rather than re-sending
the system message.

**What it makes possible**: test 7 ("Cancel it"). Turn 2's planner sees
turn 1's full message list, so the LLM can resolve "it" to the prior
`order_id=5678` without any explicit anaphora-resolution code.

### Long-term memory (LTM) — MySQL customer_memory table

**Storage**: `customer_memory` table in MySQL, persisted across sessions
and process restarts.

```sql
CREATE TABLE customer_memory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    mem_key VARCHAR(100) NOT NULL,    -- 'preference' | 'late_delivery' | …
    value TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_customer_key (customer_id, mem_key)
);
```

`mem_key` is a free-form label the LLM categorizes itself — not a
pre-defined enum — so it can group related facts naturally.

**How it's accessed**: through two tools the planner can call:

- `read_customer_memory(customer_id)` — `SELECT … ORDER BY created_at DESC`
- `write_customer_memory(customer_id, key, value)` — `INSERT INTO …`

**When the planner decides to use it**: triggered by a combination of the
tools' docstrings and explicit rules in `PLANNER_SYSTEM`:

```
Memory:
- When the user says "remember", "I prefer", or states a lasting fact,
  call write_customer_memory with key='preference'…
- If the user uses words like "again" or "still", check
  read_customer_memory to find related prior issues…
```

**Personalization flow** (test 10): user 3 says "My order is late again".
The "again" trigger fires `read_customer_memory(3)`, which returns the
seeded `late_delivery` and `complaint` entries. The planner sees the
history in its next turn and produces a response that explicitly
acknowledges the repeat issue.

### STM vs LTM — at a glance

| | Short-term (STM) | Long-term (LTM) |
|---|---|---|
| Storage | LangGraph MemorySaver (memory) | MySQL `customer_memory` |
| Index | `thread_id` (per conversation) | `customer_id` (per customer) |
| Granularity | Full message list | Key-value entries |
| Lifetime | Until container restart | Persistent across sessions |
| Trigger | Automatic (every invoke) | Explicit tool call |
| Who decides what to remember | Captures everything | LLM judgement |
| Retrieval | Auto-fed to next turn | LLM queries on demand |
| Typical use | Pronoun resolution | Preferences, recurring issues |
| Tests it satisfies | 7 | 8, 9, 10 |

The two systems are complementary: STM handles the *immediate context* of an
ongoing conversation; LTM holds *durable facts* about a customer that
should survive any single conversation. The planner uses both transparently
via the same `messages` list — STM through the checkpointer, LTM through
tool results that get appended to `messages` as `ToolMessage` blocks.

## Verifier rules

- Tool result `found: false` → verdict fail, reason includes the tool name
  and missing entity id.
- Tool result `success: false` → verdict fail, reason copied from the tool's
  `reason` field.
- Otherwise → verdict pass.

The refund tool's own preconditions (status ∈ {delivered, shipped}) handle
business-rule violations before the verifier even sees them; the verifier is a
second-line audit layer.

## Spec deviations

| Spec PDF says | We do | Why |
|---|---|---|
| LTM in `customer_memory` table **and** `memory.md` (test 8) | LTM in `customer_memory` table only | Single source of truth; queryable, joinable. |
| `customer_memory.key` column | `customer_memory.mem_key` column | `KEY` is a MySQL reserved word. |
| Optional vector DB | Skipped | Not required by any of the 11 tests. |
| Anthropic Claude direct API | OpenRouter with DeepSeek V4 Flash | User has OpenRouter credits, not Anthropic ones. OpenAI-compatible API; same LangGraph code. |
