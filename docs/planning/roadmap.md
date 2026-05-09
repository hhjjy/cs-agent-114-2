# 路線圖 — Customer Service Agent

> **目的**：給你做決策用。不是歷史紀錄，是「現在要不要做這個」的判斷依據。
>
> 最後更新：2026-05-08 · Demo：2026-05-17 或 18 · 剩 ~10 天

---

## 現況一句話

**11/11 tests 全綠 + Streamlit UI + 三項加值（Memory Update 節點 / Security review / 架構圖 + 學習指南）。Spec 達標 + 加分。**

---

## Spec 合規檢查

| Spec 要求 | 狀態 | 來源 |
|---|---|---|
| 5 個 node：Planner → Tools → Memory Update → Verifier → Final Response | ✅ | spec §2.2 |
| 4+ tools | ✅ 有 6 個 | spec §4 |
| 4 張 MySQL 表（customers / orders / complaints / customer_memory） | ✅ | spec §5 |
| ReAct paradigm | ✅ | spec §2.1 |
| STM (LangGraph checkpointer) | ✅ | spec §3.3.1 |
| LTM (MySQL) | ✅ | spec §3.3.2 |
| Verifier 防止 hallucination | ✅ | spec §3.4 |
| 11 test cases | ✅ 全綠 | spec §9 |
| 可選的 vector DB | ⏭ 跳過 | spec 寫 optional |

**結論：spec 完全達標。再做任何東西都是加分項，不是補洞。**

---

## 時程概覽

```mermaid
gantt
    title Customer Service Agent — 剩 10 天
    dateFormat  YYYY-MM-DD
    axisFormat  %m/%d

    section 已完成
    Phase 1 骨架        :done, p1, 2026-04-15, 4d
    Phase 2 5 tools     :done, p2, after p1, 3d
    Phase 3 STM+LTM     :done, p3, after p2, 3d
    Phase 4 Verifier    :done, p4, after p3, 2d
    Phase 5 UI          :done, p5, after p4, 2d
    Phase 6 文件        :done, p6, after p5, 2d
    Polish + 加值       :done, polish, after p6, 7d

    section 待辦
    Demo rehearsal 1   :crit, r1, 2026-05-10, 1d
    搭檔對齊 + slides  :s1, after r1, 3d
    Backup plan        :b1, 2026-05-13, 1d
    Demo rehearsal 2   :crit, r2, 2026-05-15, 1d
    Buffer day         :buf, 2026-05-16, 1d
    DEMO               :crit, milestone, 2026-05-17, 2d
```

---

## 待決策事項

每一項列：**做的好處** / **不做的後果** / **預估工時**。決策由你。

### A. UI 視覺化升級（Mermaid 路徑圖 + token 顯示）
- 之前做過、剛還原。**已知可行**，重做~30 分鐘。
- **做**：demo 視覺感更強，能展示「思考路徑」這個賣點。
- **不做**：Streamlit 平面 expander 也夠用，老師看得懂 trace 就行。
- **建議**：⚠ 若有時間再做，**不是必須**。

### B. Plan-and-Execute 研究腳本
- 之前做過、剛還原。重做 ~3 小時。
- **做**：Q&A 被問「為什麼選 ReAct？」可以講「我比較過 P&E，發現 ReAct 在多輪對話更穩」。深度展示。
- **不做**：可以用嘴巴解釋，沒實證但風險不高。
- **建議**：✅ 值得。是 Q&A 強答案。

### C. Demo backup 影片
- 預錄 30-60 秒 highlight reel。~1 小時。
- **做**：demo 當天 OpenRouter 掛了 / 網路卡也能繼續。
- **不做**：當天若 LLM API 出問題會非常慘。
- **建議**：✅✅ **必做**。風險太高，便宜的保險。

### D. Slides / talking points
- 搭檔的工作。你需要做的：跟他同步「現在多了哪些東西」。~30 分鐘溝通。
- **做**：搭檔 demo 講解一致。
- **不做**：他可能漏講 security / Memory Update 等加分項。
- **建議**：✅ **必做**。週一前約一次同步。

### E. 完整 11 case 在 Streamlit 上跑一遍
- 約 30 分鐘。
- **做**：抓到任何 UI 邊角 bug。
- **不做**：demo 當場炸的風險。
- **建議**：✅✅ **必做**。

### F. Token / cost 量測表
- 跑 11 case 收集 token 數，做張表。~1 小時。
- **做**：報告寫「平均每 query 用 X token、$Y」很專業。
- **不做**：少一張漂亮表，不影響功能分。
- **建議**：⚠ 想拉高分再做。

### G. 架構比較表（ReAct vs P&E vs Reflexion）
- 純文字 markdown 表。~30 分鐘。依賴 B 完成。
- **做**：報告 / Q&A 加分。
- **不做**：少一個 talking point。
- **建議**：⚠ 跟 B 綁一起。

---

## 待辦優先序（按建議）

| 順序 | 項目 | 工時 | 必/選 |
|---|---|---|---|
| 1 | E. 11 case 在 UI 跑一遍 | 30m | **必** |
| 2 | C. Backup 影片 | 1h | **必** |
| 3 | D. 跟搭檔同步 | 30m | **必** |
| 4 | B. Plan-and-Execute 研究腳本 | 3h | 推 |
| 5 | G. 架構比較表 | 30m | 推 |
| 6 | A. UI 視覺化升級 | 30m | 選 |
| 7 | F. Token 量測表 | 1h | 選 |

**最少投入**：項目 1+2+3 = **2 小時** → demo 安全。
**完整投入**：1~5 = **5.5 小時** → demo 強勢。
**全包**：1~7 = **7 小時** → demo 滿分嘗試。

---

## Demo 風險清單

| 風險 | 機率 | 緩解 |
|---|---|---|
| OpenRouter API 當機 | 低 | 預錄影片（C） |
| 網路慢／卡 | 中 | 本地預先 warmup；改用熱點 |
| MySQL container 沒起來 | 低 | demo 前 5 分鐘 `docker compose up -d` 確認 |
| LLM hallucinate（編造 tool） | 低 | Verifier 會抓；指出這正是 verifier 的價值 |
| 老師問搭檔不會的問題 | 中 | D 同步要做好 |
| 老師問你不會的問題 | 中 | 詳閱 docs/design/architecture.md + 學習指南 |

---

## Q&A 預備

| 問 | 答 |
|---|---|
| 為什麼選 ReAct 不是 Plan-and-Execute？ | spec 規定 + ReAct 適合多輪對話、不需要先 plan；P&E 適合單次任務（如果做了 B 可以講有實測） |
| 為什麼 Memory Update 跟 Verifier 是兩個 node？ | spec §2.2 要求 + 關注點分離（一個管狀態、一個管正確性） |
| LTM 為什麼用 MySQL 不用向量資料庫？ | spec 寫 vector DB optional；11 個 test 都是 key-value 查詢，不需要語義搜尋 |
| customer_id 為什麼用 InjectedState 不從 LLM 拿？ | 安全考量（F01）：LLM 可被 prompt injection 操縱身分；InjectedState 由 orchestrator 強制 |
| DeepSeek vs GPT-4？ | OpenRouter 做 router，model 可隨時換（一行 .env）；DeepSeek V4 Flash 便宜 + 快 |
| Streamlit checkpointer 為什麼用記憶體而不存 DB？ | thread_id 短期會話用，重啟即清空；持久化的東西放 LTM table |

---

## 參考連結（內部）

- 文件總索引：[`docs/README.md`](../README.md)
- 完整實作計畫：[`docs/superpowers/plans/2026-05-07-customer-service-agent.md`](../superpowers/plans/2026-05-07-customer-service-agent.md)
- 架構文件：[`docs/design/architecture.md`](../design/architecture.md)
- 設計方法論：[`docs/design/methodology.md`](../design/methodology.md)
- 安全審查：[`docs/reviews/security_review.md`](../reviews/security_review.md)
- 邊界測試報告：[`docs/reviews/edge_case_report.md`](../reviews/edge_case_report.md)
- 學習指南：[`docs/學習指南.md`](../學習指南.md)
- Self-eval：[`docs/reviews/self_evaluation.md`](../reviews/self_evaluation.md)
