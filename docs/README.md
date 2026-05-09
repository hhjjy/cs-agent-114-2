# 文件索引

> Customer Service Agent — LLM Project 1 (大語言, 114-2)
>
> 本資料夾收錄專案所有文件。下面依**讀者角色**列出建議閱讀順序。

---

## 我是誰，要看哪些？

### 🧑‍🏫 老師 / 評審 / 來測試的人
照下列順序看 30 分鐘可以掌握全貌：

1. [`../README.md`](../README.md) — 怎麼跑這個專案（含 Docker 啟動）
2. [`reviews/self_evaluation.md`](reviews/self_evaluation.md) — 11 個 spec 測試結果表
3. [`design/architecture.md`](design/architecture.md) — 系統設計（英文，給報告用）
4. [`design/architecture_detailed.png`](design/architecture_detailed.png) — 系統視覺圖

進階：
- [`reviews/security_review.md`](reviews/security_review.md) — OWASP-style 安全審查（F01–F11）
- [`reviews/edge_case_report.md`](reviews/edge_case_report.md) — 對抗性／邊界輸入測試報告

### 🧑‍🎓 我自己（本作者）／搭檔複習用
- [`學習指南.md`](學習指南.md) — 中文自學主要文件，從零開始講整個專案
- [`design/methodology.md`](design/methodology.md) — 設計方法論（架構決策 + 提示詞工程）
- [`planning/roadmap.md`](planning/roadmap.md) — 路線圖、決策點、Q&A 預備

### 🛠 想接手改動的人
1. 先看 [`design/architecture.md`](design/architecture.md) 了解節點結構
2. 再看 [`design/methodology.md`](design/methodology.md) 了解「為什麼這樣設計」
3. 改動前看 [`reviews/security_review.md`](reviews/security_review.md) 認識安全防線
4. 完整實作計畫在 [`superpowers/plans/`](superpowers/plans/)、原始 spec 在 [`superpowers/specs/`](superpowers/specs/)

---

## 文件清單（按主題分類）

### `design/` — 設計時期文件
| 檔案 | 用途 | 語言 |
|---|---|---|
| [`architecture.md`](design/architecture.md) | 節點層級設計、控制流、資料流、spec 偏離說明 | EN |
| [`architecture.mmd`](design/architecture.mmd) | LangGraph 自動生成的 graph mermaid 原始檔 | — |
| [`architecture.png`](design/architecture.png) | 上面 mermaid 渲染後的圖 | — |
| [`architecture_detailed.mmd`](design/architecture_detailed.mmd) | 手寫的完整系統圖（UI + LLM + tools + DB + auth） | — |
| [`architecture_detailed.png`](design/architecture_detailed.png) | 上面 mermaid 渲染後的圖 | — |
| [`methodology.md`](design/methodology.md) | 設計方法論：架構/安全/提示詞工程怎麼想出來的 | 中 |

### `reviews/` — 評估與審查
| 檔案 | 用途 | 怎麼產生 |
|---|---|---|
| [`self_evaluation.md`](reviews/self_evaluation.md) | 11 個 spec 測試的結果表 | `pytest -m full_demo` 自動寫入 |
| [`security_review.md`](reviews/security_review.md) | OWASP-style 安全審查（F01–F11） | 手寫 |
| [`edge_case_report.md`](reviews/edge_case_report.md) | 12 個對抗性／模糊邊界測試報告 | `python scripts/edge_case_runner.py` 跑後手寫 |

### `planning/` — 規劃文件
| 檔案 | 用途 |
|---|---|
| [`roadmap.md`](planning/roadmap.md) | spec 合規檢查、決策點 A–G、demo 風險清單、Q&A 預備 |

### 根層
| 檔案 | 用途 |
|---|---|
| [`學習指南.md`](學習指南.md) | 中文自學主要文件（37K，從零開始解釋整個專案） |

### `superpowers/` — 設計階段產出
| 路徑 | 用途 |
|---|---|
| [`superpowers/specs/2026-05-07-customer-service-agent-design.md`](superpowers/specs/2026-05-07-customer-service-agent-design.md) | brainstorming 階段的 design spec |
| [`superpowers/plans/2026-05-07-customer-service-agent.md`](superpowers/plans/2026-05-07-customer-service-agent.md) | 完整 step-by-step 實作計畫 |

---

## 按生命週期看

```
        設計階段              開發階段              審查階段              demo
          │                    │                    │                    │
  ┌───────┼─────────┐  ┌──────┴────┐         ┌─────┴─────┐         ┌────┴────┐
  │ specs/         │  │ design/   │         │ reviews/  │         │ planning/│
  │ plans/         │  │ - arch.md │         │ - sec     │         │ - roadmap│
  │                │  │ - method  │         │ - edge    │         │          │
  │                │  │           │         │ - self_ev │         │          │
  └────────────────┘  └───────────┘         └───────────┘         └─────────┘
          ↓
   超出 Claude
   /brainstorm 範圍
```

- **specs/** + **plans/** 是 brainstorming 階段的產出，做為設計依據
- **design/** 是實作時的設計參考
- **reviews/** 是實作完成後對成品的稽核
- **planning/** 是 demo 前的策略文件

---

## 自動產生的文件

下列文件由腳本／測試產生，**不要手改**（會被覆蓋）：

| 檔案 | 由誰產生 | 何時跑 |
|---|---|---|
| `design/architecture.png` + `.mmd` | `scripts/generate_architecture_diagram.py` | 改了 graph 結構後 |
| `design/architecture_detailed.png` | `scripts/generate_architecture_diagram.py`（手寫 .mmd 後渲染） | 改了 `.mmd` 後 |
| `reviews/self_evaluation.md` | `tests/test_full_demo.py` (pytest -m full_demo) | demo 前 |

手寫文件（`architecture.md`、`methodology.md`、`security_review.md`、`edge_case_report.md`、`roadmap.md`、`學習指南.md`）就是手寫的 Markdown，直接編輯即可。

---

## 如果你只看一份

**老師／評審看**：[`reviews/self_evaluation.md`](reviews/self_evaluation.md) — 11 個測試的結果表，最直接對照 spec。

**作者自己複習**：[`學習指南.md`](學習指南.md) — 完整、中文、含程式碼解析。

**想理解設計理念**：[`design/methodology.md`](design/methodology.md) — 為什麼用 InjectedState、提示詞為什麼那樣寫。
