# Architecture — Customer Service Agent

## Overview

A LangGraph state machine implementing the ReAct (Reason + Act) pattern. The
planner reasons about user intent, calls tools, and the verifier records an
audit verdict for each tool execution before the planner produces the final
response.

![Graph diagram](./architecture.png)

(`architecture.mmd` is the Mermaid source — render at https://mermaid.live if
the PNG is missing.)

## Control flow

```
START → planner ──(no tool calls)──→ respond → END
              │
              └──(tool calls)──→ tools → verifier → planner (loop)
```

The graph keeps looping `planner → tools → verifier → planner` until the planner
emits a turn with no tool calls (i.e. it has enough information to answer),
which routes to `respond` and ends the turn.

## Nodes

### Planner
LLM (DeepSeek V4 Flash via OpenRouter) with all six tools bound. Each invocation
sees the full message history (via the LangGraph checkpointer) plus a system
prompt describing the agent's role, multi-step reasoning rules, and memory
guidance. Decides whether to call tools or answer directly.

### ToolNode
LangGraph's prebuilt node that executes any tool calls emitted by the planner.
Results are appended to `messages` as `ToolMessage` blocks.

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
    customer_id: int | None
    last_order_id: int | None
    verifier_verdict: Literal["pass", "fail"] | None
    verifier_reason: str | None
```

`messages` is the canonical conversation log. The checkpointer persists it per
`thread_id`, giving short-term memory across turns.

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

## Memory model

- **Short-term (STM)**: LangGraph `MemorySaver` checkpoints the full `messages`
  list per `thread_id`. This is what makes test 7 work — turn 2's "Cancel it"
  has the prior turn's order_id in context.
- **Long-term (LTM)**: `customer_memory` table. Read on demand by the planner
  when the user asks about history (test 8) or uses words like "again" (test
  10). Written when the user states a preference (test 9) or after notable
  events.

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
