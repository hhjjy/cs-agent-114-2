# Intelligent Customer Service Agent — Design Spec

**Course**: 大語言 (LLM), 114-2 — Project 1
**Demo**: 2026-05-18 / 2026-05-19 (Google Meet)
**Hard deadline**: 2026-05-17 08:00 (Moodle submission — confirm date/day with instructor; spec PDF says "Sunday May 18" but May 18 is a Monday)
**Team**: 2 members. This author owns code; partner owns report, documentation, and self-evaluation table.

## 1. Goal

Build a ReAct-style customer-service agent on LangGraph that answers natural-language queries by reasoning, calling MySQL-backed tools, maintaining short- and long-term memory, and verifying its outputs. Must pass the 11 test cases listed in §9 of the project PDF.

## 2. Tech stack

| Layer | Choice | Rationale |
|---|---|---|
| Language | Python 3.11+ | LangGraph is Python-first |
| Agent framework | LangGraph + **langchain-openai** | Spec mandates LangGraph; OpenRouter is OpenAI-compatible |
| LLM | **DeepSeek V4 Flash** (`deepseek/deepseek-v4-flash`) via OpenRouter | User preference; MoE 284B/13B-activated, 1M context, $0.14/$0.28 per 1M tokens, explicitly tuned for agent workflows |
| LLM gateway | OpenRouter (`https://openrouter.ai/api/v1`) | User has credits; lets us swap models without code change if V4 Flash misbehaves |
| LLM features | `reasoning_effort: "high"` on verifier node (V4 Flash supports it); JSON-mode for tool calls; retry-with-feedback on malformed tool JSON | Verifier benefits from deeper reasoning; planner needs structure |
| Streaming | OpenAI-compat SSE everywhere the response feeds Streamlit | Live token display in the demo's reasoning trace panel |
| Database | MySQL 8 in Docker | Spec mandates MySQL; Docker isolates from host |
| UI | Streamlit | Best demo experience over Google Meet screen-share |
| Tests | pytest | Each spec test case = one test function |
| Config | python-dotenv | Standard for API keys + DB creds |

> **Model swap is one config line.** `langchain-openai`'s `ChatOpenAI(base_url=..., model=...)` lets us drop in `anthropic/claude-sonnet-4.5`, `openai/gpt-4o-mini`, or `meta-llama/llama-3.3-70b-instruct` if V4 Flash struggles with tool routing on test 6 or 11.

## 3. Repository layout

```
.
├── docker-compose.yml          # MySQL 8 service
├── .env.example                # OPENROUTER_API_KEY, MYSQL_*
├── requirements.txt
├── README.md                   # Setup, run, troubleshooting
├── sql/
│   ├── schema.sql              # 4 tables from spec §5 (with mem_key rename)
│   └── seed.sql                # Sample customers/orders covering test IDs
├── src/agent/
│   ├── __init__.py
│   ├── state.py                # AgentState TypedDict
│   ├── llm.py                  # ChatOpenAI factory pointed at OpenRouter; model id from env
│   ├── db.py                   # MySQL connection helper
│   ├── graph.py                # Build & compile the LangGraph
│   ├── nodes/
│   │   ├── planner.py          # LLM picks intent + tool calls
│   │   ├── tools.py            # ToolNode wrapper
│   │   ├── memory.py           # Memory update node
│   │   ├── verifier.py         # Validates tool outputs / blocks bad refunds
│   │   └── respond.py          # Generates final NL response
│   └── tools/
│       ├── order_lookup.py
│       ├── customer_profile.py
│       ├── refund.py
│       ├── complaint_logger.py
│       └── memory_tools.py     # read/write_customer_memory
├── app/
│   └── streamlit_app.py        # Chat UI + reasoning trace panel
├── tests/
│   ├── conftest.py             # MySQL fixtures, seed/cleanup
│   ├── test_01_intent_parsing.py
│   ├── test_02_order_lookup.py
│   ├── test_03_customer_profile.py
│   ├── test_04_refund.py
│   ├── test_05_complaint_logger.py
│   ├── test_06_multi_step.py
│   ├── test_07_short_term_memory.py
│   ├── test_08_ltm_read.py
│   ├── test_09_ltm_write.py
│   ├── test_10_personalization.py
│   ├── test_11_verifier_invalid.py
│   └── test_full_demo.py       # Runs all 11; emits logs/*.json + self_evaluation.md
├── docs/
│   ├── architecture.md         # Node-by-node description (for partner's report)
│   ├── architecture.png        # Auto-generated from graph
│   └── self_evaluation.md      # 11-row table populated by test_full_demo
└── logs/                       # Per-test JSON traces (prompt + tool calls + response)
```

## 4. LangGraph workflow

```
START
  │
  ▼
[planner]  ── LLM with tool definitions; emits ToolCall(s) or final answer
  │
  ▼  conditional: tool_calls present?
  ├── yes → [tools]            ── executes the chosen tool(s)
  │           │
  │           ▼
  │         [memory_update]    ── writes salient facts to customer_memory
  │           │
  │           ▼
  │         [verifier]         ── checks preconditions / detects hallucinations
  │           │
  │           ▼  conditional: pass?
  │           ├── pass → back to [planner] (loop until planner returns no tool_calls)
  │           └── fail → [respond] (with corrective context)
  │
  └── no  → [respond]          ── generate final NL message
              │
              ▼
            END
```

- **Checkpointer**: `MemorySaver()` in dev, `SqliteSaver` for persistence across Streamlit reruns. Keyed by `thread_id` (Streamlit session id).

## 5. State

```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    customer_id: int | None      # known after first profile lookup
    last_order_id: int | None    # for STM resolution ("Cancel it")
    verifier_verdict: Literal["pass", "fail"] | None
    verifier_reason: str | None
```

`customer_id` is set in the Streamlit sidebar at session start; for headless tests it's passed in as a system message.

## 6. Tools

| Tool | Args | SQL / action | Tests |
|---|---|---|---|
| `order_lookup` | `order_id: int` | `SELECT * FROM orders WHERE order_id = %s` | 1, 2, 6, 7, 11 |
| `customer_profile` | `customer_id: int` | `SELECT * FROM customers WHERE customer_id = %s` | 3 |
| `refund` | `order_id: int` | `UPDATE orders SET status='refund_requested' WHERE order_id=%s AND status IN ('delivered','shipped')` | 4, 6, 11 |
| `complaint_logger` | `customer_id, order_id, issue` | `INSERT INTO complaints (customer_id, order_id, issue, status) VALUES (%s,%s,%s,'open')` | 5 |
| `read_customer_memory` | `customer_id` | `SELECT mem_key, value FROM customer_memory WHERE customer_id=%s ORDER BY created_at DESC` | 8, 10 |
| `write_customer_memory` | `customer_id, key, value` | `INSERT INTO customer_memory (customer_id, mem_key, value) VALUES (%s,%s,%s)` | 9 |

All tools return JSON-serializable dicts so the planner can reason over them.

## 7. Memory model

- **Short-term (STM)**: LangGraph checkpointer stores the full `messages` list per `thread_id`. The planner sees prior turns, enabling references like "Cancel it".
- **Long-term (LTM)**: `customer_memory` table. Memory node writes after notable events:
  - Refund requested → `key="refund_history", value="order_<id> at <ts>"`
  - Complaint filed → `key="complaint", value="<issue>"`
  - User states preference → `key="preference", value="<text>"` (test 9)
  - Order late → `key="late_delivery", value="order_<id>"` (feeds test 10's "again" detection)
- Planner reads LTM at the start of each turn and includes it in the system prompt.

## 8. Verifier rules

| Rule | Triggers |
|---|---|
| Order id must exist | Refund or order_lookup returning no row → block (test 11) |
| Refund requires status ∈ {delivered, shipped} | Refund on a pending order → block |
| Complaint requires order_id to exist | Insert with bogus order_id → block |
| Numeric facts in response must appear in tool outputs | Best-effort regex on order ids, dates, amounts |

On block, verifier sets `verifier_verdict="fail"` and `verifier_reason="..."`; respond node uses this to produce a polite refusal.

## 9. Database schema

Per spec §5, with one deviation: `customer_memory.key` → `customer_memory.mem_key` (`KEY` is a MySQL reserved word; using backticks works but renaming is cleaner). Documented in README.

**Seed data requirements** (driven by §9 of the project PDF):
- `orders.order_id ∈ {1001, 2222, 5678, 7890, 12345}` — referenced by tests 1, 2, 4, 5, 6.
- `7890` seeded with `status='delivered'` so test 6's conditional refund succeeds.
- `0000` deliberately **not** seeded — test 11 requires the verifier to reject an unknown order.
- At least one customer with prior `customer_memory` entries (`late_delivery`, `complaint`) to satisfy tests 8 and 10.

## 10. Streamlit UI

Two-column layout:
- **Left (60%)**: chat input + message history (user / assistant bubbles).
- **Right (40%)**: live reasoning trace — collapsible cards per node showing planner thoughts, tool calls + arguments, tool results, verifier verdict.
- **Sidebar**: customer_id selector (dropdown of seeded customers), "Reset session" button, current thread_id display.

The trace panel is the demo's selling point — it makes the ReAct loop visible.

## 11. Testing

- `conftest.py` provides a `db` fixture that truncates the four tables and re-seeds before each test, plus a `graph` fixture that compiles the LangGraph with an in-memory checkpointer.
- Each test file (`test_NN_*.py`) invokes `graph.invoke({"messages": [...], "customer_id": <id>}, config={"configurable": {"thread_id": <test-id>}})`, then asserts:
  1. The expected tool was called (inspect `messages` for `ToolCall`).
  2. The response contains expected substrings (e.g., "refund_requested" for test 4).
  3. For verifier tests: response contains a refusal phrase, no DB mutation occurred.
- Test 7 (STM "Cancel it") sends two sequential turns sharing the same `thread_id` so the checkpointer carries `last_order_id` forward.
- `test_full_demo.py` runs all 11 in order, writing per-test JSON traces to `logs/` and regenerating `docs/self_evaluation.md`.

## 12. Deliverables for partner (report side)

| Artifact | Source | Purpose |
|---|---|---|
| `docs/architecture.png` | `graph.get_graph().draw_mermaid_png()` | Diagram for report |
| `docs/architecture.md` | Hand-written | Node descriptions for report |
| `docs/self_evaluation.md` | Generated by `test_full_demo.py` | The required self-evaluation table |
| `logs/test_NN_*.json` | Test runner | Evidence: prompt, tool calls, response |
| `README.md` | Hand-written | Setup + run for grader reproduction |

## 13. Implementation phasing

Per user preference: "framework first, then experiments." Build the skeleton end-to-end before fleshing out individual capabilities.

1. **Phase 1 — Skeleton**: docker-compose MySQL up; schema + seed loaded; one trivial tool (`order_lookup`); planner→tools→respond minimal graph; one passing test (test 2).
2. **Phase 2 — All tools**: implement remaining 5 tools; tests 1, 3, 4, 5, 6 pass.
3. **Phase 3 — Memory**: add memory node + LTM tools + checkpointer; tests 7, 8, 9, 10 pass.
4. **Phase 4 — Verifier**: add verifier node + precondition rules; test 11 passes.
5. **Phase 5 — Streamlit UI**: chat + reasoning trace.
6. **Phase 6 — Partner deliverables**: regenerate diagram, populate self-evaluation, write README.

Each phase ends with `pytest` green and the demo runnable.

## 14. Risks

| Risk | Mitigation |
|---|---|
| OpenRouter rate limits / credit exhaustion mid-demo | Pre-warm a `gpt-4o-mini` fallback model id in `.env`; flip with one env var if V4 Flash fails. |
| DeepSeek tool-call JSON occasionally malformed | Planner node retries once with explicit error message in the next user turn ("the previous tool call had invalid JSON: ..."). |
| Docker Desktop not running on demo day | README instructs starting Docker before launch; have a 30-second smoke test in `make demo`. |
| MySQL reserved word `key` | Renamed column to `mem_key`. |
| Demo over Google Meet — Streamlit might lag | CLI fallback: `python -m agent.cli` runs the same graph in terminal. |
| Date contradiction in instructor email ("Sunday May 18") | Confirm with instructor whether deadline is Sun May 17 or Mon May 18 at 08:00. |

## 15. Documented deviations from project PDF

| PDF says | We do | Why |
|---|---|---|
| LTM in `customer_memory` table **and** `memory.md` (test 8) | LTM in `customer_memory` table only | One source of truth; `memory.md` would diverge from DB. Cleaner to query. |
| `customer_memory.key` column | `customer_memory.mem_key` column | `KEY` is a MySQL reserved word. |
| Optional vector DB | Skipped | Not required by any of the 11 tests. Time saved goes to UI/tests. |

## 16. Out of scope

- Vector database / semantic memory (spec marks optional; no test requires it).
- Authentication, rate limiting, multi-tenant.
- Production deployment.
- Anything not contributing to the 11 test cases or the live demo.
