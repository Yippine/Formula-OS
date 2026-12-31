---
title: "F1 — ADR（Architecture Decision Record，決策留痕）"
parent: agent-role-ss-architecture
related: [ss-architecture-model-atam, ss-architecture-model-c4]
---

# F1：ADR（Architecture Decision Record）

$$\text{起源核心主張}: \text{Michael Nygard 2011 提出；輕量文字化決策留痕，取代冗長難維護之架構文件}$$

$$\text{業界存活層} = L_2\;\text{廣採（GitHub Well-known ADR 範本廣泛沿用，社群 adr-tools CLI）}$$

## 結構（決策記錄本體）

$$\text{ADR} = \{\text{Title},\;\text{Status（proposed/accepted/deprecated/superseded）},\;\text{Context},\;\text{Decision},\;\text{Consequences（含 tradeoff 取捨）}\}$$

- **Context**：促使此決策的力量（技術/組織/時程約束），不預設答案，只陳述張力。
- **Decision**：明確陳述選定方案，語氣肯定（"We will..."），非條件式。
- **Consequences**：正負後果皆列，含放棄的替代方案為何被捨棄之取捨說明——此段落即 tradeoff 分析之落點。

## 不可變性本質

$$\text{ADR 傳統上核准後即不可變}\quad\text{（記錄某時間點之決策，若需變更} \to \text{新增後續 ADR 標記 superseded，而非改寫原檔）}$$

$$\text{與 AGENTS.md 等「活文件」之別（2026 趨勢觀察）}: \text{AI coding agent 時代出現隨架構演進持續更新之活文件} \to \text{反映 automation 對「紀錄」關注的新張力，但尚未取代 ADR 不可變決策留痕本質，二者現屬互補而非替代}$$

## 落地治理延伸

$$\text{architecture fitness functions} = \text{以可執行程式碼將架構決策轉為自動化檢查（依賴規則/分層邊界）}\quad\text{使決策具備持續可驗證性——是 decide→ADR 步驟後的落地治理機制}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- 輕量落檔：markdown + 編號檔案（`docs/adr/0001-xxx.md`）
- CLI 輔助：adr-tools
- fitness function 綁定：依賴規則掃描器（如 ArchUnit、dependency-cruiser）綁定 CI，違反即建置失敗

## 組合可能性

$$\text{與 ATAM 之關係}: \text{ATAM 前置於 ADR} \to \text{ATAM 產出 tradeoff 分析結論，轉譯為 ADR 之 Consequences 段落}$$

$$\text{與 C4 之關係}: \text{ADR 答「為什麼」（why），C4 答「是什麼」（what），並用構成「圖 + 文」雙軌文件化標準組合}$$

$$\delta(F_1) = \text{Context+Decision+Consequences}(\text{決策留痕}) \to \text{不可變性}(\text{superseded 而非改寫}) \mid \text{fitness function}(\text{持續驗證}) \mid L_2\text{廣採}$$
