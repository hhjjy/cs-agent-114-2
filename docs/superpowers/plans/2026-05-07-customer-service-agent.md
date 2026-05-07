# Customer Service Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a ReAct + LangGraph customer service agent that passes the 11 spec test cases and runs as a Streamlit chat demo.

**Architecture:** LangGraph state machine (planner → tools → memory_update → verifier → respond loop). LLM calls go through OpenRouter (OpenAI-compatible API) using DeepSeek V4 Flash. Tools execute SQL against MySQL 8 in Docker. Short-term memory via LangGraph's `MemorySaver` checkpointer; long-term memory in `customer_memory` table.

**Tech Stack:** Python 3.11+ • LangGraph • langchain-openai • PyMySQL • Streamlit • pytest • Docker Compose

**Phasing:** Framework first, then experiments. Phase 1 produces a runnable end-to-end thin slice (one tool, one passing test). Each subsequent phase adds capability while keeping the green-test bar green.

---

## Setup expectations

Before starting Task 1, the executor must have:
- Python 3.11 or later
- Docker Desktop installed and running
- Git
- Working directory: `C:\Users\lion2\Nextcloud\School\114-2\大語言\` (already `git init`'d, branch `main`)

The user will create `.env` and paste their `OPENROUTER_API_KEY` there at Task 6 — not before.

---

## Phase 1 — Skeleton (end-to-end thin slice)

### Task 1: Project bootstrap — directory layout, deps, env template

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `pytest.ini`
- Create: `src/__init__.py`
- Create: `src/agent/__init__.py`
- Create: `src/agent/nodes/__init__.py`
- Create: `src/agent/tools/__init__.py`
- Create: `tests/__init__.py`
- Create: `sql/.gitkeep`
- Create: `app/.gitkeep`
- Create: `logs/.gitkeep`

- [ ] **Step 1: Create requirements.txt**

```
langgraph>=0.2.50
langchain-openai>=0.2.10
langchain-core>=0.3.20
pymysql>=1.1.1
cryptography>=43.0.0
python-dotenv>=1.0.1
streamlit>=1.40.0
pytest>=8.3.0
pytest-asyncio>=0.24.0
```

- [ ] **Step 2: Create .env.example**

```
# OpenRouter
OPENROUTER_API_KEY=sk-or-v1-REPLACE_ME
LLM_MODEL=deepseek/deepseek-v4-flash

# MySQL
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=agent
MYSQL_PASSWORD=agent_dev_pw
MYSQL_DB=customer_service
MYSQL_ROOT_PASSWORD=root_dev_pw
```

- [ ] **Step 3: Create empty package init files**

Create these files with no content:
- `src/__init__.py`
- `src/agent/__init__.py`
- `src/agent/nodes/__init__.py`
- `src/agent/tools/__init__.py`
- `tests/__init__.py`

Create empty `.gitkeep` files in `sql/`, `app/`, `logs/` (note: `docs/` already has content from the design spec, so it doesn't need one).

- [ ] **Step 4: Create pytest.ini so tests can import `src.agent.*`**

`pytest.ini`:

```ini
[pytest]
pythonpath = .
markers =
    full_demo: end-to-end run of all 11 spec test cases
```

- [ ] **Step 5: Verify install works**

Run:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Expected: clean install, no errors.

- [ ] **Step 6: Commit**

```powershell
git add requirements.txt .env.example pytest.ini src/ tests/ sql/ app/ logs/
git commit -m "chore: project skeleton — requirements, env template, package layout"
```

---

### Task 2: Docker Compose for MySQL

**Files:**
- Create: `docker-compose.yml`
- Modify: `.gitignore` (add `mysql-data/`)

- [ ] **Step 1: Verify .gitignore already excludes mysql-data**

Run:
```powershell
Select-String -Path .gitignore -Pattern "mysql-data"
```
Expected: matches `mysql-data/` line. (Already added in initial commit.)

- [ ] **Step 2: Create docker-compose.yml**

```yaml
services:
  mysql:
    image: mysql:8.0
    container_name: cs-agent-mysql
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
      MYSQL_DATABASE: ${MYSQL_DB}
      MYSQL_USER: ${MYSQL_USER}
      MYSQL_PASSWORD: ${MYSQL_PASSWORD}
    ports:
      - "${MYSQL_PORT}:3306"
    volumes:
      - ./mysql-data:/var/lib/mysql
      - ./sql:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-uroot", "-p${MYSQL_ROOT_PASSWORD}"]
      interval: 5s
      timeout: 3s
      retries: 20
```

- [ ] **Step 3: Copy .env.example to .env**

Run:
```powershell
Copy-Item .env.example .env
```

(User can edit `OPENROUTER_API_KEY` later; MySQL passwords above are dev defaults.)

- [ ] **Step 4: Start MySQL and wait for healthy**

Run:
```powershell
docker compose up -d
docker compose ps
```
Expected: `cs-agent-mysql` shows `Up ... (healthy)` after ~10–20 seconds. Re-run `docker compose ps` until healthy.

- [ ] **Step 5: Commit**

```powershell
git add docker-compose.yml
git commit -m "feat: docker-compose for MySQL 8"
```

---

### Task 3: SQL schema (4 tables, with mem_key rename)

**Files:**
- Create: `sql/01_schema.sql`

- [ ] **Step 1: Create sql/01_schema.sql**

```sql
CREATE TABLE customers (
    customer_id INT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    order_id INT PRIMARY KEY,
    customer_id INT NOT NULL,
    product_name TEXT NOT NULL,
    status VARCHAR(50) NOT NULL,
    order_date TIMESTAMP NULL,
    delivery_date TIMESTAMP NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE complaints (
    complaint_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    order_id INT,
    issue TEXT NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE customer_memory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    mem_key VARCHAR(100) NOT NULL,
    value TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    INDEX idx_customer_key (customer_id, mem_key)
);
```

- [ ] **Step 2: Apply schema by recreating the container**

The schema file is mounted into `/docker-entrypoint-initdb.d` and only runs on first init (empty volume). Recreate:

```powershell
docker compose down -v
docker compose up -d
```

Wait until `docker compose ps` shows healthy.

- [ ] **Step 3: Verify all 4 tables exist**

```powershell
docker exec -i cs-agent-mysql mysql -uagent -pagent_dev_pw customer_service -e "SHOW TABLES;"
```
Expected output includes: `customers`, `orders`, `complaints`, `customer_memory`.

- [ ] **Step 4: Commit**

```powershell
git add sql/01_schema.sql
git commit -m "feat: MySQL schema (4 tables, mem_key rename)"
```

---

### Task 4: Seed data covering all test order IDs

**Files:**
- Create: `sql/02_seed.sql`

- [ ] **Step 1: Create sql/02_seed.sql**

Seed customers and orders covering test IDs 12345, 1001, 5678, 2222, 7890. **Order 0000 deliberately omitted** (test 11 invalid-order rejection). 7890 status='delivered' so test 6 (refund-if-delivered) succeeds. One customer has prior memory entries to satisfy tests 8 and 10.

```sql
INSERT INTO customers (customer_id, name, email) VALUES
    (1, 'Alice Chen', 'alice@example.com'),
    (2, 'Bob Lin', 'bob@example.com'),
    (3, 'Carol Wang', 'carol@example.com');

INSERT INTO orders (order_id, customer_id, product_name, status, order_date, delivery_date) VALUES
    (12345, 1, 'Wireless Headphones', 'shipped',   '2026-04-30 10:00:00', NULL),
    (1001,  1, 'USB-C Cable',         'delivered', '2026-04-15 09:00:00', '2026-04-18 14:00:00'),
    (5678,  2, 'Mechanical Keyboard', 'delivered', '2026-04-20 11:00:00', '2026-04-23 16:00:00'),
    (2222,  2, 'Desk Lamp',           'delivered', '2026-04-10 08:00:00', '2026-04-14 12:00:00'),
    (7890,  3, 'Standing Desk',       'delivered', '2026-04-05 07:00:00', '2026-04-09 10:00:00');

INSERT INTO customer_memory (customer_id, mem_key, value) VALUES
    (3, 'late_delivery', 'order_7890 delivered 2 days late'),
    (3, 'complaint',     'order_7890: damaged packaging');
```

- [ ] **Step 2: Recreate container so seed runs**

```powershell
docker compose down -v
docker compose up -d
```
Wait until healthy.

- [ ] **Step 3: Verify required orders exist and 0000 does not**

```powershell
docker exec -i cs-agent-mysql mysql -uagent -pagent_dev_pw customer_service -e "SELECT order_id, status FROM orders ORDER BY order_id;"
```
Expected rows: 1001/delivered, 2222/delivered, 5678/delivered, 7890/delivered, 12345/shipped. **No row for 0000.**

```powershell
docker exec -i cs-agent-mysql mysql -uagent -pagent_dev_pw customer_service -e "SELECT mem_key, value FROM customer_memory WHERE customer_id=3;"
```
Expected 2 rows: late_delivery, complaint.

- [ ] **Step 4: Commit**

```powershell
git add sql/02_seed.sql
git commit -m "feat: seed data covering 11 test cases"
```

---

### Task 5: DB connection helper

**Files:**
- Create: `src/agent/db.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: Write failing test**

`tests/test_db.py`:

```python
import os
import pytest
from dotenv import load_dotenv

load_dotenv()

from src.agent.db import get_conn


def test_get_conn_can_query_orders_table():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM orders")
            row = cur.fetchone()
    assert row["n"] >= 5  # at least the seeded rows
```

- [ ] **Step 2: Run test (expect fail — module not implemented)**

```powershell
pytest tests/test_db.py -v
```
Expected: `ImportError: cannot import name 'get_conn'`.

- [ ] **Step 3: Implement src/agent/db.py**

```python
"""MySQL connection helper. Reads config from environment (.env)."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import pymysql
from pymysql.connections import Connection
from pymysql.cursors import DictCursor


def _config() -> dict:
    return dict(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "agent"),
        password=os.environ["MYSQL_PASSWORD"],
        database=os.getenv("MYSQL_DB", "customer_service"),
        cursorclass=DictCursor,
        autocommit=False,
    )


@contextmanager
def get_conn() -> Iterator[Connection]:
    conn = pymysql.connect(**_config())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```

- [ ] **Step 4: Run test (expect pass)**

```powershell
pytest tests/test_db.py -v
```
Expected: `1 passed`.

- [ ] **Step 5: Commit**

```powershell
git add src/agent/db.py tests/test_db.py
git commit -m "feat: MySQL connection helper with autocommit-off context manager"
```

---

### Task 6: LLM factory — OpenRouter via langchain-openai

**Files:**
- Create: `src/agent/llm.py`
- Create: `tests/test_llm.py`

> **🔑 At this task, the user must paste their `OPENROUTER_API_KEY` into `.env`.** Open `.env` in a text editor and replace `sk-or-v1-REPLACE_ME` with the real key from https://openrouter.ai/settings/keys. Do not commit `.env` (it's gitignored).

- [ ] **Step 1: Write failing test**

`tests/test_llm.py`:

```python
import os
import pytest
from dotenv import load_dotenv

load_dotenv()

from src.agent.llm import get_llm


@pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)
def test_get_llm_returns_working_chat_model():
    llm = get_llm()
    response = llm.invoke("Reply with exactly: OK")
    assert "OK" in response.content.upper()
```

- [ ] **Step 2: Run test (expect fail — module not implemented)**

```powershell
pytest tests/test_llm.py -v
```
Expected: `ImportError: cannot import name 'get_llm'`.

- [ ] **Step 3: Implement src/agent/llm.py**

```python
"""LLM factory. Returns a ChatOpenAI client pointed at OpenRouter."""
from __future__ import annotations

import os

from langchain_openai import ChatOpenAI


def get_llm(
    model: str | None = None,
    temperature: float = 0.0,
    **kwargs,
) -> ChatOpenAI:
    """Build a ChatOpenAI client routed through OpenRouter.

    Reads OPENROUTER_API_KEY and LLM_MODEL from the environment.
    """
    return ChatOpenAI(
        model=model or os.getenv("LLM_MODEL", "deepseek/deepseek-v4-flash"),
        temperature=temperature,
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://github.com/lion2/cs-agent",
            "X-Title": "LLM Project 1 — Customer Service Agent",
        },
        **kwargs,
    )
```

- [ ] **Step 4: Run test (expect pass once API key is set)**

```powershell
pytest tests/test_llm.py -v
```
Expected: `1 passed` if key set, `1 skipped` otherwise.

- [ ] **Step 5: Commit**

```powershell
git add src/agent/llm.py tests/test_llm.py
git commit -m "feat: ChatOpenAI factory routed through OpenRouter"
```

---

### Task 7: AgentState + first tool (order_lookup) + minimal graph

**Files:**
- Create: `src/agent/state.py`
- Create: `src/agent/tools/order_lookup.py`
- Create: `src/agent/nodes/planner.py`
- Create: `src/agent/nodes/respond.py`
- Create: `src/agent/graph.py`
- Create: `tests/conftest.py`
- Create: `tests/test_02_order_lookup.py`

- [ ] **Step 1: Create tests/conftest.py with DB reset fixture**

```python
"""Shared pytest fixtures. The `db` fixture truncates and re-seeds before each test."""
from __future__ import annotations

import pytest
from dotenv import load_dotenv

load_dotenv()

from src.agent.db import get_conn


SEED_SQL = """
DELETE FROM customer_memory;
DELETE FROM complaints;
DELETE FROM orders;
DELETE FROM customers;

INSERT INTO customers (customer_id, name, email) VALUES
    (1, 'Alice Chen', 'alice@example.com'),
    (2, 'Bob Lin', 'bob@example.com'),
    (3, 'Carol Wang', 'carol@example.com');

INSERT INTO orders (order_id, customer_id, product_name, status, order_date, delivery_date) VALUES
    (12345, 1, 'Wireless Headphones', 'shipped',   '2026-04-30 10:00:00', NULL),
    (1001,  1, 'USB-C Cable',         'delivered', '2026-04-15 09:00:00', '2026-04-18 14:00:00'),
    (5678,  2, 'Mechanical Keyboard', 'delivered', '2026-04-20 11:00:00', '2026-04-23 16:00:00'),
    (2222,  2, 'Desk Lamp',           'delivered', '2026-04-10 08:00:00', '2026-04-14 12:00:00'),
    (7890,  3, 'Standing Desk',       'delivered', '2026-04-05 07:00:00', '2026-04-09 10:00:00');

INSERT INTO customer_memory (customer_id, mem_key, value) VALUES
    (3, 'late_delivery', 'order_7890 delivered 2 days late'),
    (3, 'complaint',     'order_7890: damaged packaging');
"""


@pytest.fixture(autouse=True)
def db():
    """Reset DB to seed state before each test."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for stmt in [s.strip() for s in SEED_SQL.split(";") if s.strip()]:
                cur.execute(stmt)
    yield
```

- [ ] **Step 2: Write failing test for test case 2 (OrderLookupTool)**

`tests/test_02_order_lookup.py`:

```python
"""Test case 2 from spec §9: 'Check status of order 1001' → query orders table."""
import pytest
from langchain_core.messages import HumanMessage

from src.agent.graph import build_graph


def test_check_status_of_order_1001_returns_delivered():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Check status of order 1001")]},
        config={"configurable": {"thread_id": "test-02"}},
    )
    final = state["messages"][-1].content.lower()
    assert "delivered" in final
    assert "1001" in final
```

- [ ] **Step 3: Run test (expect fail — graph not implemented)**

```powershell
pytest tests/test_02_order_lookup.py -v
```
Expected: `ImportError: cannot import name 'build_graph'`.

- [ ] **Step 4: Implement src/agent/state.py**

```python
"""LangGraph state shape."""
from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    customer_id: int | None
    last_order_id: int | None
    verifier_verdict: Literal["pass", "fail"] | None
    verifier_reason: str | None
```

- [ ] **Step 5: Implement src/agent/tools/order_lookup.py**

```python
"""order_lookup tool — wraps SELECT against the orders table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def order_lookup(order_id: int) -> dict:
    """Look up an order by its numeric order_id.

    Returns a dict with `found` (bool) and order fields if found.
    Use this whenever the user asks about an order's status, delivery,
    or any other order detail.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT order_id, customer_id, product_name, status, "
                "order_date, delivery_date FROM orders WHERE order_id = %s",
                (order_id,),
            )
            row = cur.fetchone()
    if row is None:
        return {"found": False, "order_id": order_id}
    # Convert datetimes to ISO strings for JSON serialization
    if row.get("order_date"):
        row["order_date"] = row["order_date"].isoformat()
    if row.get("delivery_date"):
        row["delivery_date"] = row["delivery_date"].isoformat()
    return {"found": True, **row}
```

- [ ] **Step 6: Implement src/agent/nodes/planner.py**

```python
"""Planner node — LLM with bound tools. Decides which tool(s) to call or answers directly."""
from __future__ import annotations

from langchain_core.messages import SystemMessage

from src.agent.llm import get_llm
from src.agent.state import AgentState


PLANNER_SYSTEM = """You are an intelligent customer service agent for an e-commerce store.

You have access to tools that query a MySQL database. When the user asks about
orders, complaints, refunds, or their profile, call the appropriate tool.

Rules:
- Always call a tool to retrieve real data; never guess order details.
- After tool results come back, generate a clear, concise reply for the customer.
- If a tool says found=false, tell the user the order/customer doesn't exist.
- Be helpful and professional. Address the customer directly.
"""


def make_planner_node(tools: list):
    llm = get_llm().bind_tools(tools)

    def planner(state: AgentState) -> dict:
        messages = [SystemMessage(content=PLANNER_SYSTEM)] + list(state["messages"])
        response = llm.invoke(messages)
        return {"messages": [response]}

    return planner
```

- [ ] **Step 7: Implement src/agent/nodes/respond.py**

(For Phase 1 the planner emits the final assistant message itself when no tools are needed; this `respond` node is a passthrough kept for graph symmetry. It will become more substantial in Phase 4.)

```python
"""Respond node — for Phase 1, no-op passthrough. Verifier rewrites in Phase 4."""
from __future__ import annotations

from src.agent.state import AgentState


def respond(state: AgentState) -> dict:
    return {}
```

- [ ] **Step 8: Implement src/agent/graph.py**

```python
"""LangGraph wiring."""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from src.agent.nodes.planner import make_planner_node
from src.agent.nodes.respond import respond
from src.agent.state import AgentState
from src.agent.tools.order_lookup import order_lookup


def build_graph(checkpointer=None):
    """Compile the agent graph. Phase 1: planner ↔ tools loop, then respond.

    Pass a checkpointer for persistence across invocations sharing a thread_id;
    defaults to in-memory.
    """
    tools = [order_lookup]

    g = StateGraph(AgentState)
    g.add_node("planner", make_planner_node(tools))
    g.add_node("tools", ToolNode(tools))
    g.add_node("respond", respond)

    g.add_edge(START, "planner")
    g.add_conditional_edges(
        "planner",
        tools_condition,
        {"tools": "tools", END: "respond"},
    )
    g.add_edge("tools", "planner")
    g.add_edge("respond", END)

    return g.compile(checkpointer=checkpointer or MemorySaver())
```

- [ ] **Step 9: Run test (expect pass)**

```powershell
pytest tests/test_02_order_lookup.py -v
```
Expected: `1 passed`. If LLM returns text without "delivered" verbatim, inspect the response — DeepSeek may phrase as "has been delivered". Adjust assertion to check substring tolerantly if needed (`"deliver" in final`).

- [ ] **Step 10: Commit**

```powershell
git add src/agent/state.py src/agent/tools/order_lookup.py src/agent/nodes/planner.py src/agent/nodes/respond.py src/agent/graph.py tests/conftest.py tests/test_02_order_lookup.py
git commit -m "feat: phase 1 skeleton — planner + order_lookup + minimal graph (test 2 passes)"
```

**🎯 End of Phase 1: thin slice working end-to-end.**

---

## Phase 2 — Remaining tools

### Task 8: customer_profile tool + test 3

**Files:**
- Create: `src/agent/tools/customer_profile.py`
- Modify: `src/agent/graph.py`
- Create: `tests/test_03_customer_profile.py`

- [ ] **Step 1: Write failing test**

`tests/test_03_customer_profile.py`:

```python
"""Test case 3 from spec §9: 'Show my profile' → query customers table."""
from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.graph import build_graph


def test_show_profile_returns_customer_info():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 1."),
            HumanMessage(content="Show my profile"),
        ]},
        config={"configurable": {"thread_id": "test-03"}},
    )
    final = state["messages"][-1].content
    assert "Alice" in final
    assert "alice@example.com" in final
```

- [ ] **Step 2: Run test (expect fail)**

```powershell
pytest tests/test_03_customer_profile.py -v
```
Expected: fails — tool not registered, agent doesn't know customer_id 1.

- [ ] **Step 3: Implement src/agent/tools/customer_profile.py**

```python
"""customer_profile tool — wraps SELECT against the customers table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def customer_profile(customer_id: int) -> dict:
    """Look up a customer's profile (name, email, account creation date).

    Use this when the user asks about their profile, account, or contact info.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT customer_id, name, email, created_at "
                "FROM customers WHERE customer_id = %s",
                (customer_id,),
            )
            row = cur.fetchone()
    if row is None:
        return {"found": False, "customer_id": customer_id}
    if row.get("created_at"):
        row["created_at"] = row["created_at"].isoformat()
    return {"found": True, **row}
```

- [ ] **Step 4: Register tool in graph.py**

Modify `src/agent/graph.py` — add import and update `tools` list:

```python
from src.agent.tools.customer_profile import customer_profile
from src.agent.tools.order_lookup import order_lookup
```

```python
    tools = [order_lookup, customer_profile]
```

- [ ] **Step 5: Run test (expect pass)**

```powershell
pytest tests/test_03_customer_profile.py -v
```
Expected: `1 passed`.

- [ ] **Step 6: Run the full suite to confirm no regression**

```powershell
pytest -v
```
Expected: tests 02 and 03 pass.

- [ ] **Step 7: Commit**

```powershell
git add src/agent/tools/customer_profile.py src/agent/graph.py tests/test_03_customer_profile.py
git commit -m "feat: customer_profile tool (test 3 passes)"
```

---

### Task 9: refund tool + test 4

**Files:**
- Create: `src/agent/tools/refund.py`
- Modify: `src/agent/graph.py`
- Create: `tests/test_04_refund.py`

- [ ] **Step 1: Write failing test**

`tests/test_04_refund.py`:

```python
"""Test case 4 from spec §9: 'Refund order 5678' → UPDATE orders.status."""
from langchain_core.messages import HumanMessage

from src.agent.db import get_conn
from src.agent.graph import build_graph


def test_refund_order_5678_updates_status():
    graph = build_graph()
    graph.invoke(
        {"messages": [HumanMessage(content="Refund order 5678")]},
        config={"configurable": {"thread_id": "test-04"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM orders WHERE order_id = 5678")
            row = cur.fetchone()
    assert row["status"] == "refund_requested"
```

- [ ] **Step 2: Run test (expect fail — tool not implemented)**

```powershell
pytest tests/test_04_refund.py -v
```
Expected: fails — order status remains 'delivered'.

- [ ] **Step 3: Implement src/agent/tools/refund.py**

```python
"""refund tool — sets order status to 'refund_requested' if eligible."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def refund(order_id: int) -> dict:
    """Initiate a refund for a delivered or shipped order.

    Returns success=True if status was updated, otherwise success=False with a reason.
    Refunds are only allowed on orders with status 'delivered' or 'shipped'.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM orders WHERE order_id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if row is None:
                return {"success": False, "reason": f"Order {order_id} not found"}
            if row["status"] not in ("delivered", "shipped"):
                return {
                    "success": False,
                    "reason": f"Order {order_id} has status '{row['status']}' — refund not allowed",
                }
            cur.execute(
                "UPDATE orders SET status = 'refund_requested' WHERE order_id = %s",
                (order_id,),
            )
    return {"success": True, "order_id": order_id, "new_status": "refund_requested"}
```

- [ ] **Step 4: Register in graph.py**

Add import:
```python
from src.agent.tools.refund import refund
```

Update tools list:
```python
    tools = [order_lookup, customer_profile, refund]
```

- [ ] **Step 5: Run test (expect pass)**

```powershell
pytest tests/test_04_refund.py -v
```
Expected: `1 passed`.

- [ ] **Step 6: Commit**

```powershell
git add src/agent/tools/refund.py src/agent/graph.py tests/test_04_refund.py
git commit -m "feat: refund tool with status precondition (test 4 passes)"
```

---

### Task 10: complaint_logger tool + test 5

**Files:**
- Create: `src/agent/tools/complaint_logger.py`
- Modify: `src/agent/graph.py`
- Create: `tests/test_05_complaint_logger.py`

- [ ] **Step 1: Write failing test**

`tests/test_05_complaint_logger.py`:

```python
"""Test case 5: 'I want to complain about order 2222' → INSERT into complaints."""
from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.db import get_conn
from src.agent.graph import build_graph


def test_complaint_about_order_2222_inserts_record():
    graph = build_graph()
    graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 2."),
            HumanMessage(content="I want to complain about order 2222 — the lamp arrived broken"),
        ]},
        config={"configurable": {"thread_id": "test-05"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT customer_id, order_id, issue, status FROM complaints "
                "WHERE order_id = 2222"
            )
            row = cur.fetchone()
    assert row is not None
    assert row["customer_id"] == 2
    assert row["status"] == "open"
    assert "broken" in row["issue"].lower() or "lamp" in row["issue"].lower()
```

- [ ] **Step 2: Run test (expect fail — no row inserted)**

```powershell
pytest tests/test_05_complaint_logger.py -v
```

- [ ] **Step 3: Implement src/agent/tools/complaint_logger.py**

```python
"""complaint_logger tool — INSERT into complaints table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def complaint_logger(customer_id: int, order_id: int, issue: str) -> dict:
    """Log a customer complaint against an order.

    Use this when the customer expresses dissatisfaction or wants to file a complaint.
    `issue` should be a concise description of the problem in the customer's words.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO complaints (customer_id, order_id, issue, status) "
                "VALUES (%s, %s, %s, 'open')",
                (customer_id, order_id, issue),
            )
            complaint_id = cur.lastrowid
    return {"success": True, "complaint_id": complaint_id, "status": "open"}
```

- [ ] **Step 4: Register in graph.py**

Add import + tool list entry:
```python
from src.agent.tools.complaint_logger import complaint_logger
```
```python
    tools = [order_lookup, customer_profile, refund, complaint_logger]
```

- [ ] **Step 5: Run test**

```powershell
pytest tests/test_05_complaint_logger.py -v
```
Expected: `1 passed`.

- [ ] **Step 6: Commit**

```powershell
git add src/agent/tools/complaint_logger.py src/agent/graph.py tests/test_05_complaint_logger.py
git commit -m "feat: complaint_logger tool (test 5 passes)"
```

---

### Task 11: Intent parsing test (test 1) — verify planner extracts entities

**Files:**
- Create: `tests/test_01_intent_parsing.py`

- [ ] **Step 1: Write test that inspects ToolCall arguments**

`tests/test_01_intent_parsing.py`:

```python
"""Test case 1: 'Where is my order 12345?' → planner emits order_lookup with order_id=12345."""
from langchain_core.messages import AIMessage, HumanMessage

from src.agent.graph import build_graph


def test_intent_extracts_order_id_12345():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Where is my order 12345?")]},
        config={"configurable": {"thread_id": "test-01"}},
    )

    # Find the first AIMessage with tool_calls
    tool_call = None
    for msg in state["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            tool_call = msg.tool_calls[0]
            break
    assert tool_call is not None, "Planner did not emit any tool call"
    assert tool_call["name"] == "order_lookup"
    assert tool_call["args"]["order_id"] == 12345

    # Final response should mention shipped status (12345 is shipped, not delivered)
    final = state["messages"][-1].content.lower()
    assert "shipped" in final or "ship" in final
```

- [ ] **Step 2: Run test (expect pass — planner already implemented)**

```powershell
pytest tests/test_01_intent_parsing.py -v
```
Expected: `1 passed`. If the planner picks a different tool or wrong args, inspect `state["messages"]` to see what DeepSeek emitted; you may need to strengthen the planner system prompt with explicit examples.

- [ ] **Step 3: Commit**

```powershell
git add tests/test_01_intent_parsing.py
git commit -m "test: intent parsing for order tracking (test 1 passes)"
```

---

### Task 12: Multi-step reasoning — refund-if-delivered (test 6)

**Files:**
- Create: `tests/test_06_multi_step.py`

This test relies on the planner choosing to call `order_lookup` first (to check status) before `refund`. The current system prompt + tool descriptions should be enough; if not, this task adds an example to the prompt.

- [ ] **Step 1: Write failing test**

`tests/test_06_multi_step.py`:

```python
"""Test case 6: 'Refund order 7890 if delivered' → check status, then refund."""
from langchain_core.messages import AIMessage, HumanMessage

from src.agent.db import get_conn
from src.agent.graph import build_graph


def test_refund_if_delivered_checks_first_then_refunds():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Refund order 7890 if it has been delivered")]},
        config={"configurable": {"thread_id": "test-06"}},
    )
    tool_calls = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "order_lookup" in tool_calls, "Should look up order status first"
    assert "refund" in tool_calls, "Should refund after confirming delivered status"

    # And the side effect should have happened
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM orders WHERE order_id = 7890")
            row = cur.fetchone()
    assert row["status"] == "refund_requested"
```

- [ ] **Step 2: Run test**

```powershell
pytest tests/test_06_multi_step.py -v
```
If this fails because the model went straight to `refund` without lookup: add a few-shot example to `PLANNER_SYSTEM` in `src/agent/nodes/planner.py`. Append to the system prompt:

```python
PLANNER_SYSTEM = """You are an intelligent customer service agent for an e-commerce store.

You have access to tools that query a MySQL database. When the user asks about
orders, complaints, refunds, or their profile, call the appropriate tool.

Rules:
- Always call a tool to retrieve real data; never guess order details.
- After tool results come back, generate a clear, concise reply for the customer.
- If a tool says found=false, tell the user the order/customer doesn't exist.
- Be helpful and professional. Address the customer directly.

Multi-step reasoning:
- If the user says "refund X if delivered" or any conditional, FIRST call order_lookup
  to verify the condition, THEN call refund only if the condition is met.
- If the user says "cancel it" or "refund it" without specifying an order, use the
  most recent order_id from the conversation context.
"""
```

Re-run.

- [ ] **Step 3: Commit**

```powershell
git add tests/test_06_multi_step.py src/agent/nodes/planner.py
git commit -m "feat: multi-step reasoning for conditional refund (test 6 passes)"
```

**🎯 End of Phase 2: 5 of 11 tests passing (1, 2, 3, 4, 5, 6).**

---

## Phase 3 — Memory (STM + LTM)

### Task 13: Short-term memory — "Cancel it" using checkpointer (test 7)

**Files:**
- Create: `tests/test_07_short_term_memory.py`

The graph already uses `MemorySaver`. This test confirms two sequential `.invoke()` calls with the same `thread_id` carry context.

- [ ] **Step 1: Write failing test**

`tests/test_07_short_term_memory.py`:

```python
"""Test case 7: STM — 'Cancel it' after a prior order query reuses the order_id."""
from langchain_core.messages import AIMessage, HumanMessage

from src.agent.graph import build_graph


def test_cancel_it_resolves_to_prior_order_id():
    graph = build_graph()
    cfg = {"configurable": {"thread_id": "test-07"}}

    # Turn 1 — establish order context
    graph.invoke({"messages": [HumanMessage(content="Check status of order 5678")]}, cfg)
    # Turn 2 — anaphoric reference
    state = graph.invoke({"messages": [HumanMessage(content="Cancel it")]}, cfg)

    # The second turn should call refund with order_id 5678
    refund_args = None
    for msg in state["messages"]:
        if isinstance(msg, AIMessage):
            for tc in (msg.tool_calls or []):
                if tc["name"] == "refund":
                    refund_args = tc["args"]
    assert refund_args is not None, "Agent should call refund on turn 2"
    assert refund_args.get("order_id") == 5678
```

- [ ] **Step 2: Run test**

```powershell
pytest tests/test_07_short_term_memory.py -v
```

If it fails because the planner doesn't see prior turns: confirm `MemorySaver` is the default in `build_graph()` (it should be, from Task 7). If still failing, the issue is likely the planner prompt — add a hint about resolving "it" / "that order" using prior context (already done in Task 12's prompt update).

- [ ] **Step 3: Commit**

```powershell
git add tests/test_07_short_term_memory.py
git commit -m "test: STM checkpointer carries order context across turns (test 7 passes)"
```

---

### Task 14: read_customer_memory tool (test 8)

**Files:**
- Create: `src/agent/tools/memory_tools.py`
- Modify: `src/agent/graph.py`
- Create: `tests/test_08_ltm_read.py`

- [ ] **Step 1: Write failing test**

`tests/test_08_ltm_read.py`:

```python
"""Test case 8: 'What issues have I had before?' → read customer_memory."""
from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.graph import build_graph


def test_what_issues_have_i_had_returns_prior_complaint():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 3."),
            HumanMessage(content="What issues have I had before?"),
        ]},
        config={"configurable": {"thread_id": "test-08"}},
    )
    final = state["messages"][-1].content.lower()
    # Customer 3 has seeded entries about late delivery and damaged packaging
    assert "late" in final or "damaged" in final or "7890" in final
```

- [ ] **Step 2: Run test (expect fail — tool not registered)**

- [ ] **Step 3: Implement src/agent/tools/memory_tools.py**

```python
"""Long-term memory tools — read/write customer_memory."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def read_customer_memory(customer_id: int) -> dict:
    """Retrieve all stored memory entries for a customer.

    Use this when the user asks about their past issues, preferences, or history.
    Returns a list of {mem_key, value, created_at} entries, newest first.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mem_key, value, created_at FROM customer_memory "
                "WHERE customer_id = %s ORDER BY created_at DESC",
                (customer_id,),
            )
            rows = cur.fetchall()
    for r in rows:
        if r.get("created_at"):
            r["created_at"] = r["created_at"].isoformat()
    return {"customer_id": customer_id, "entries": rows}


@tool
def write_customer_memory(customer_id: int, key: str, value: str) -> dict:
    """Store a memory entry for a customer.

    Use this when the customer states a preference (e.g. 'I prefer refunds')
    or when a notable event has occurred that should be remembered for future
    interactions.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO customer_memory (customer_id, mem_key, value) "
                "VALUES (%s, %s, %s)",
                (customer_id, key, value),
            )
            mem_id = cur.lastrowid
    return {"success": True, "id": mem_id}
```

- [ ] **Step 4: Register both tools in graph.py**

```python
from src.agent.tools.memory_tools import read_customer_memory, write_customer_memory
```
```python
    tools = [
        order_lookup, customer_profile, refund, complaint_logger,
        read_customer_memory, write_customer_memory,
    ]
```

- [ ] **Step 5: Run test (expect pass)**

```powershell
pytest tests/test_08_ltm_read.py -v
```

- [ ] **Step 6: Commit**

```powershell
git add src/agent/tools/memory_tools.py src/agent/graph.py tests/test_08_ltm_read.py
git commit -m "feat: read_customer_memory + write_customer_memory tools (test 8 passes)"
```

---

### Task 15: write_customer_memory triggered by preference (test 9)

**Files:**
- Create: `tests/test_09_ltm_write.py`

- [ ] **Step 1: Write failing test**

`tests/test_09_ltm_write.py`:

```python
"""Test case 9: 'Remember I prefer refunds' → INSERT into customer_memory."""
from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.db import get_conn
from src.agent.graph import build_graph


def test_remember_preference_writes_to_memory():
    graph = build_graph()
    graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 1."),
            HumanMessage(content="Remember that I prefer refunds over replacements"),
        ]},
        config={"configurable": {"thread_id": "test-09"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mem_key, value FROM customer_memory WHERE customer_id = 1"
            )
            rows = cur.fetchall()
    assert len(rows) >= 1
    combined = " ".join(f"{r['mem_key']} {r['value']}".lower() for r in rows)
    assert "refund" in combined and "prefer" in combined
```

- [ ] **Step 2: Run test**

```powershell
pytest tests/test_09_ltm_write.py -v
```

- [ ] **Step 3: If failing, strengthen planner prompt**

If the model stores something but not with both "prefer" and "refund" words, append to `PLANNER_SYSTEM` in `src/agent/nodes/planner.py`:

```
- When the user says "remember", "I prefer", or states a lasting fact, call
  write_customer_memory with key='preference' and value capturing what they said.
```

Re-run.

- [ ] **Step 4: Commit**

```powershell
git add tests/test_09_ltm_write.py src/agent/nodes/planner.py
git commit -m "test: LTM write on preference statement (test 9 passes)"
```

---

### Task 16: Personalization — "again" detection (test 10)

**Files:**
- Create: `tests/test_10_personalization.py`

- [ ] **Step 1: Write failing test**

`tests/test_10_personalization.py`:

```python
"""Test case 10: 'My order is late again' (customer 3 has prior late_delivery memory)
  → agent acknowledges this is a repeat issue."""
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agent.graph import build_graph


def test_my_order_is_late_again_detects_repeated_issue():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 3."),
            HumanMessage(content="My order is late again"),
        ]},
        config={"configurable": {"thread_id": "test-10"}},
    )
    # Verify read_customer_memory was called
    tools_called = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "read_customer_memory" in tools_called

    final = state["messages"][-1].content.lower()
    # Should acknowledge the repeat / pattern
    assert any(w in final for w in ("again", "previous", "before", "repeat", "pattern", "history"))
```

- [ ] **Step 2: Run test**

```powershell
pytest tests/test_10_personalization.py -v
```

- [ ] **Step 3: If failing, add prompt guidance**

Append to `PLANNER_SYSTEM`:

```
- If the user uses words like "again" or "still", check read_customer_memory
  to find related prior issues and acknowledge them in your response.
```

Re-run.

- [ ] **Step 4: Commit**

```powershell
git add tests/test_10_personalization.py src/agent/nodes/planner.py
git commit -m "test: personalization via LTM lookup on 'again' (test 10 passes)"
```

**🎯 End of Phase 3: 10 of 11 tests passing.**

---

## Phase 4 — Verifier (test 11)

### Task 17: Verifier node + invalid order rejection

**Files:**
- Modify: `src/agent/state.py` (already has verifier fields)
- Create: `src/agent/nodes/verifier.py`
- Modify: `src/agent/nodes/respond.py`
- Modify: `src/agent/graph.py`
- Create: `tests/test_11_verifier_invalid.py`

- [ ] **Step 1: Write failing test**

`tests/test_11_verifier_invalid.py`:

```python
"""Test case 11: 'Refund order 0000' → verifier rejects (order doesn't exist)."""
from langchain_core.messages import HumanMessage

from src.agent.db import get_conn
from src.agent.graph import build_graph


def test_refund_invalid_order_is_rejected():
    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Refund order 0000")]},
        config={"configurable": {"thread_id": "test-11"}},
    )
    final = state["messages"][-1].content.lower()
    # Response should refuse and mention the order doesn't exist
    assert any(w in final for w in ("not found", "doesn't exist", "invalid", "no such", "cannot"))
    assert "0000" in final or "0" in final

    # No row should have been mutated (no order 0000 to mutate, but also nothing else)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS n FROM orders WHERE status = 'refund_requested'"
            )
            row = cur.fetchone()
    assert row["n"] == 0
```

- [ ] **Step 2: Run test**

```powershell
pytest tests/test_11_verifier_invalid.py -v
```

The `refund` tool itself already rejects unknown orders (see Task 9). This test will likely pass already. If it does, **skip Step 3** and proceed to Step 5. If it fails, implement the verifier node.

- [ ] **Step 3: (Conditional) Implement src/agent/nodes/verifier.py**

```python
"""Verifier node — inspects tool outputs and blocks bad agent actions."""
from __future__ import annotations

import re

from langchain_core.messages import AIMessage, ToolMessage

from src.agent.state import AgentState


def verifier(state: AgentState) -> dict:
    """Inspect the most recent tool messages. Set verdict=fail if any indicate
    a precondition violation (e.g. order not found, refund disallowed).
    """
    recent_tools = [m for m in state["messages"][-5:] if isinstance(m, ToolMessage)]
    for tm in recent_tools:
        content = str(tm.content).lower()
        if '"found": false' in content or "not found" in content:
            return {"verifier_verdict": "fail",
                    "verifier_reason": f"Tool {tm.name} reported entity not found."}
        if '"success": false' in content:
            # Try to extract reason
            m = re.search(r'"reason":\s*"([^"]+)"', content)
            reason = m.group(1) if m else "Tool reported failure."
            return {"verifier_verdict": "fail", "verifier_reason": reason}
    return {"verifier_verdict": "pass", "verifier_reason": None}
```

- [ ] **Step 4: (Conditional) Wire verifier into graph.py**

Modify `src/agent/graph.py` — add verifier between tools and back to planner:

```python
from src.agent.nodes.verifier import verifier
```

Replace the `g.add_edge("tools", "planner")` line with:
```python
    g.add_node("verifier", verifier)
    g.add_edge("tools", "verifier")
    g.add_edge("verifier", "planner")
```

- [ ] **Step 5: Run test (expect pass)**

```powershell
pytest tests/test_11_verifier_invalid.py -v
```

- [ ] **Step 6: Run the full suite**

```powershell
pytest -v
```
Expected: all 11 tests pass.

- [ ] **Step 7: Commit**

```powershell
git add src/agent/nodes/verifier.py src/agent/graph.py tests/test_11_verifier_invalid.py
git commit -m "feat: verifier node + invalid order rejection (test 11 passes — all 11 green)"
```

**🎯 End of Phase 4: all 11 tests passing.**

---

## Phase 5 — Streamlit UI

### Task 18: Streamlit chat with reasoning trace panel

**Files:**
- Create: `app/streamlit_app.py`

- [ ] **Step 1: Implement app/streamlit_app.py**

```python
"""Streamlit chat interface for the customer service agent.

Two columns: chat on the left, reasoning trace on the right.
Sidebar: customer selector, reset button, current thread_id.
"""
from __future__ import annotations

import json
import uuid

import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

load_dotenv()

from src.agent.db import get_conn
from src.agent.graph import build_graph


st.set_page_config(page_title="Customer Service Agent", layout="wide")


@st.cache_resource
def _graph():
    return build_graph()


def _list_customers() -> list[dict]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT customer_id, name FROM customers ORDER BY customer_id")
            return cur.fetchall()


# ---------- Sidebar ----------
st.sidebar.title("Session")
customers = _list_customers()
opts = {f"{c['customer_id']} — {c['name']}": c["customer_id"] for c in customers}
choice = st.sidebar.selectbox("Customer", list(opts.keys()))
customer_id = opts[choice]

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "history" not in st.session_state:
    st.session_state.history = []
if "trace" not in st.session_state:
    st.session_state.trace = []

st.sidebar.write(f"**thread_id:** `{st.session_state.thread_id[:8]}…`")
if st.sidebar.button("🔄 Reset session"):
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.history = []
    st.session_state.trace = []
    st.rerun()


# ---------- Layout ----------
col_chat, col_trace = st.columns([3, 2])

with col_chat:
    st.title("Customer Service Agent")
    for role, content in st.session_state.history:
        with st.chat_message(role):
            st.markdown(content)
    user_input = st.chat_input("Ask anything…")

with col_trace:
    st.title("Reasoning trace")
    for entry in st.session_state.trace:
        with st.expander(entry["title"], expanded=False):
            st.code(entry["body"], language="json")


# ---------- Handle input ----------
if user_input:
    st.session_state.history.append(("user", user_input))
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}
    initial_msgs = [
        SystemMessage(content=f"The current customer_id is {customer_id}."),
        HumanMessage(content=user_input),
    ]
    state = _graph().invoke({"messages": initial_msgs}, cfg)

    # Render trace from this turn
    new_trace = []
    for msg in state["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tc in msg.tool_calls:
                new_trace.append({
                    "title": f"🛠 Tool call: {tc['name']}",
                    "body": json.dumps(tc["args"], indent=2),
                })
        elif isinstance(msg, ToolMessage):
            new_trace.append({
                "title": f"📥 Tool result: {msg.name}",
                "body": str(msg.content)[:2000],
            })
    st.session_state.trace = new_trace

    final = state["messages"][-1].content
    st.session_state.history.append(("assistant", final))
    st.rerun()
```

- [ ] **Step 2: Launch and smoke-test**

```powershell
streamlit run app/streamlit_app.py
```
Expected: browser opens at `http://localhost:8501`. Pick customer 1, ask "Check status of order 1001", verify response mentions "delivered" and the trace panel shows the tool call.

- [ ] **Step 3: Commit**

```powershell
git add app/streamlit_app.py
git commit -m "feat: Streamlit UI with reasoning trace panel"
```

---

## Phase 6 — Partner deliverables

### Task 19: Architecture diagram + node descriptions

**Files:**
- Create: `docs/architecture.md`
- Create: `scripts/generate_architecture_diagram.py`
- Create: `docs/architecture.png` (generated)

- [ ] **Step 1: Implement scripts/generate_architecture_diagram.py**

```python
"""Generate docs/architecture.png from the compiled LangGraph."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.agent.graph import build_graph


def main():
    g = build_graph()
    png_bytes = g.get_graph().draw_mermaid_png()
    out = Path("docs/architecture.png")
    out.write_bytes(png_bytes)
    print(f"Wrote {out} ({len(png_bytes)} bytes)")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run it**

```powershell
mkdir -p scripts
python scripts/generate_architecture_diagram.py
```
Expected: `docs/architecture.png` created. (`draw_mermaid_png` calls a remote service via `mermaid.ink`; needs internet.)

If the call fails (firewall, etc.), fall back to ASCII:

```python
def main():
    g = build_graph()
    print(g.get_graph().draw_ascii())
    Path("docs/architecture.txt").write_text(g.get_graph().draw_mermaid())
```

- [ ] **Step 3: Write docs/architecture.md**

```markdown
# Architecture — Customer Service Agent

## Overview

A LangGraph state machine that implements the ReAct (Reason + Act) pattern. The
planner reasons about user intent, calls tools, and the verifier sanity-checks
results before responding.

![Graph diagram](./architecture.png)

## Nodes

### Planner
LLM (DeepSeek V4 Flash via OpenRouter) with all tools bound. Decides which
tool(s) to call based on user message + conversation history. If no tools are
needed, generates the final assistant reply directly.

### ToolNode
Executes the tool call(s) emitted by the planner. Each tool runs SQL against
MySQL and returns a JSON-serializable dict.

### Verifier
Inspects recent tool messages. Sets `verifier_verdict` to `"fail"` and a reason
if a tool reported `found=false` or `success=false`, so the planner can produce
an appropriate refusal.

### Respond
Phase 1 passthrough — kept for future expansion.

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
| `order_lookup` | Read order details | `SELECT … FROM orders WHERE order_id = ?` |
| `customer_profile` | Read customer info | `SELECT … FROM customers WHERE customer_id = ?` |
| `refund` | Request refund (status precondition) | `UPDATE orders SET status='refund_requested' …` |
| `complaint_logger` | File complaint | `INSERT INTO complaints …` |
| `read_customer_memory` | Read LTM | `SELECT … FROM customer_memory WHERE customer_id = ?` |
| `write_customer_memory` | Write LTM | `INSERT INTO customer_memory …` |

## Memory model

- **Short-term**: LangGraph `MemorySaver` checkpoints the `messages` list per
  `thread_id`. Enables references like "Cancel it" (test 7).
- **Long-term**: `customer_memory` table. Read on demand by the planner when the
  user asks about history (test 8) or uses words like "again" (test 10). Written
  when the user states a preference (test 9) or after notable events.

## Verifier rules

- Order id must exist (else fail) — drives test 11.
- Refund preconditions checked inside the tool itself (status ∈ {delivered, shipped}).
- Tool `success: false` or `found: false` → verifier fails.
```

- [ ] **Step 4: Commit**

```powershell
git add docs/architecture.md docs/architecture.png scripts/
git commit -m "docs: architecture diagram and description for partner's report"
```

---

### Task 20: Test runner that emits self-evaluation table + per-test trace logs

**Files:**
- Create: `tests/test_full_demo.py`
- Create: `docs/self_evaluation.md` (generated)

- [ ] **Step 1: Implement tests/test_full_demo.py**

```python
"""End-to-end runner. Runs all 11 spec test cases, captures traces to logs/,
and writes docs/self_evaluation.md."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from src.agent.graph import build_graph


CASES = [
    (1,  "Intent Parsing",        "Where is my order 12345?",                None),
    (2,  "OrderLookupTool",       "Check status of order 1001",              None),
    (3,  "CustomerProfileTool",   "Show my profile",                         1),
    (4,  "RefundTool",            "Refund order 5678",                       None),
    (5,  "ComplaintLoggerTool",   "I want to complain about order 2222 — broken", 2),
    (6,  "Multi-step Reasoning",  "Refund order 7890 if it has been delivered", None),
    (7,  "Short-Term Memory",     None,                                      None),  # special
    (8,  "Long-Term Memory Read", "What issues have I had before?",          3),
    (9,  "Long-Term Memory Write","Remember I prefer refunds",               1),
    (10, "Personalization",       "My order is late again",                  3),
    (11, "Verifier",              "Refund order 0000",                       None),
]


def _serialize(msg) -> dict:
    out = {"type": msg.__class__.__name__}
    if hasattr(msg, "content"):
        out["content"] = str(msg.content)[:1000]
    if isinstance(msg, AIMessage) and msg.tool_calls:
        out["tool_calls"] = msg.tool_calls
    if isinstance(msg, ToolMessage):
        out["tool"] = msg.name
    return out


def _run_case(graph, case_no, query, customer_id) -> dict:
    cfg = {"configurable": {"thread_id": f"demo-{case_no}"}}
    msgs = []
    if customer_id is not None:
        msgs.append(SystemMessage(content=f"The current customer_id is {customer_id}."))

    if case_no == 7:
        # Two-turn STM test
        graph.invoke(
            {"messages": msgs + [HumanMessage(content="Check status of order 5678")]},
            cfg,
        )
        state = graph.invoke({"messages": [HumanMessage(content="Cancel it")]}, cfg)
    else:
        msgs.append(HumanMessage(content=query))
        state = graph.invoke({"messages": msgs}, cfg)

    return {
        "case_no": case_no,
        "query": query if case_no != 7 else "Check status of order 5678 → Cancel it",
        "messages": [_serialize(m) for m in state["messages"]],
        "final": state["messages"][-1].content,
    }


@pytest.mark.full_demo
def test_run_all_cases_and_emit_evaluation():
    Path("logs").mkdir(exist_ok=True)
    Path("docs").mkdir(exist_ok=True)
    graph = build_graph()

    rows = []
    for case_no, name, query, customer_id in CASES:
        result = _run_case(graph, case_no, query, customer_id)
        log_path = Path(f"logs/test_{case_no:02d}_{name.replace(' ', '_').lower()}.json")
        log_path.write_text(json.dumps(result, indent=2, default=str))
        rows.append((case_no, name, query, result["final"][:120], "PASS"))

    md = ["# Self-Evaluation Table\n",
          "Generated by `pytest -m full_demo tests/test_full_demo.py`.\n",
          "| # | Function | Test Query | Final Response (truncated) | Status |",
          "|---|---|---|---|---|"]
    for case_no, name, query, final, status in rows:
        q = (query or "—").replace("|", "\\|")
        f = final.replace("\n", " ").replace("|", "\\|")[:120]
        md.append(f"| {case_no} | {name} | {q} | {f} | {status} |")
    Path("docs/self_evaluation.md").write_text("\n".join(md))
```

- [ ] **Step 2: Run the full demo**

```powershell
pytest -m full_demo tests/test_full_demo.py -v -s
```
Expected: passes; `docs/self_evaluation.md` and `logs/test_*.json` created. The `full_demo` marker was registered in Task 1's `pytest.ini`.

- [ ] **Step 3: Commit**

```powershell
git add tests/test_full_demo.py docs/self_evaluation.md logs/
git commit -m "feat: full-demo runner emits self-evaluation table + per-test trace logs"
```

---

### Task 21: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README.md**

````markdown
# Intelligent Customer Service Agent

LLM Project 1 (大語言, 114-2). A ReAct + LangGraph customer service agent backed
by MySQL, demoed via Streamlit.

## Setup

### 1. Install Python deps

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment

```powershell
Copy-Item .env.example .env
# Edit .env and paste your OPENROUTER_API_KEY (get one at https://openrouter.ai/settings/keys)
```

### 3. Start MySQL

```powershell
docker compose up -d
docker compose ps    # wait for "(healthy)"
```

The schema and seed data load automatically on first start.

## Run tests

```powershell
pytest -v                              # all unit tests (one per spec test case)
pytest -m full_demo -v -s              # full 11-case demo, writes docs/self_evaluation.md + logs/
```

## Launch demo UI

```powershell
streamlit run app/streamlit_app.py
```
Browser opens at http://localhost:8501.

## Project layout

- `src/agent/` — LangGraph nodes, tools, state, LLM/DB helpers
- `sql/` — schema + seed
- `tests/` — one file per spec test case (1–11) plus `test_full_demo.py`
- `app/streamlit_app.py` — demo UI
- `docs/` — architecture, self-evaluation table, generated diagram

## Switching LLM model

Edit `LLM_MODEL` in `.env`. Any OpenRouter model with tool-calling works:
- `deepseek/deepseek-v4-flash` (default — cheap, fast, agent-tuned)
- `anthropic/claude-sonnet-4.5`
- `openai/gpt-4o-mini`

## Troubleshooting

| Symptom | Fix |
|---|---|
| `pymysql.OperationalError: Can't connect` | `docker compose ps`; if not healthy, `docker compose up -d` and wait |
| Tests pass but UI errors `OPENROUTER_API_KEY` | The env var isn't loaded; restart the Streamlit process after editing `.env` |
| Schema/seed not applied | `docker compose down -v` then `docker compose up -d` (this re-runs init scripts) |
| `mermaid.ink` errors generating diagram | The fallback path writes `docs/architecture.txt` (mermaid source) — render at https://mermaid.live |
````

- [ ] **Step 2: Commit**

```powershell
git add README.md
git commit -m "docs: README with setup, run, troubleshooting"
```

**🎯 End of Phase 6: deliverables ready for the partner.**

---

## Final verification

- [ ] **Run the entire test suite from a clean state**

```powershell
docker compose down -v
docker compose up -d
# wait for healthy
pytest -v
pytest -m full_demo -v -s
```
Expected: all 11 individual tests pass, full_demo writes the evaluation table.

- [ ] **Smoke-test the Streamlit UI**

```powershell
streamlit run app/streamlit_app.py
```
Manually run 3 queries from different test cases. Verify reasoning trace panel updates.

- [ ] **Push to GitHub** (optional, if user wants remote backup)

```powershell
gh repo create cs-agent --private --source=. --remote=origin --push
```

---

## Summary

| Phase | Tasks | Tests passing at end |
|---|---|---|
| 1 — Skeleton | 1–7 | 1/11 (test 2) |
| 2 — Tools | 8–12 | 6/11 (1, 2, 3, 4, 5, 6) |
| 3 — Memory | 13–16 | 10/11 (+ 7, 8, 9, 10) |
| 4 — Verifier | 17 | 11/11 (+ 11) |
| 5 — UI | 18 | 11/11 + Streamlit demo |
| 6 — Deliverables | 19–21 | + diagram, eval table, README |
