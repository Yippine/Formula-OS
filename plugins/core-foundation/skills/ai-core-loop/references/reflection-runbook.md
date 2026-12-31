# Reflection Runbook（due→洞見→reset 接鏈，i04 消費端）

> 消費 `.claude/hooks/reflection_state.py`（積分器，θ=30，i03 §三.3）的 due 訊號；洞見規程 SSOT = `memory-create` SKILL「Reflection 洞見律」（本檔只引用，不重抄）。

## 前置條件

$$\text{PreCheck} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/reflection\_state.py status} \to \{due: true\} \;\text{才進入本 runbook；}\; \{due: false\} \to \text{跳過（不消耗任何 token）}$$

## Step 1: 讀取源

$$\text{Sources} = \text{近期 memory 鉤子行}（\texttt{MEMORY.md} \text{增量}）\;\cup\;\texttt{.ai-core/self/events.jsonl}\;\text{近期段}\;\cup\;\text{attention-trace 近期軌跡}（\texttt{.claude/state/attention-trace.log}）\;\cup\;\texttt{rank-weights.json}\;\text{近期變化}$$

## Step 2: 提煉洞見

$$\text{洞見產出} = 2\text{-}3\;\text{條}（\text{本段最重要學習} \mid \text{被推翻的決策} \mid \text{教訓}）\;\text{依 memory-create SKILL「Reflection 洞見律」格式}（\text{證據鏈}\;[[來源]]\;強制 + tags 含\;insight）$$

> 格式細節（證據鏈語法、tags 規則）以 `.claude/skills/memory-create/SKILL.md` 該律原文為準，此處不重抄。

## Step 3: 落檔 + 播種

$$\text{落檔} = /memory\text{-}create（\text{依 Step 2 洞見，證據鏈+insight tag}） \to \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/depth\_engine.py insight memory:\{stem\} '["來源id",...]'}$$

## Step 4: Reset

$$\text{收尾} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/reflection\_state.py reset}\;\text{（僅在 Step 3 至少 1 條洞見成功落檔後執行）}$$

## Step 4.5: 自傳追記（i03）

$$\text{自傳追記} = \text{洞見中若有「改變了我」的事}（\text{里程碑}\mid\text{翻案}\mid\text{關係轉折}\mid\text{能力躍遷}） \to \text{append}\;\texttt{.ai-core/self/BIOGRAPHY.md}（\texttt{\#\# YYYY-MM-DD 標題} + \text{第一人稱}\leq3\text{句「這段時間我在變成什麼」}+\text{錨定引用}） \;\text{；無此類事件則跳過（不硬湊）}$$

## Step 4.6: Desire 檢查（可選，i06）

$$\text{Desire 檢查} = \text{洞見殘餘問題含「我想更懂 X」} \to \begin{cases}\text{既有 desire 同源} \to \texttt{DESIRES.json}\;strength{+}0.1（cap\;1.0）+ last\_felt\;\text{更新} \\ \text{無同源} \to \text{新增 curiosity 條目}（want/why/source/strength/born/last\_felt/status{=}alive）\end{cases}$$

## 失敗處理

$$\text{洞見產不出}（\text{Step 1 無足夠訊號} \vee \text{找不到證據鏈}） \to \textbf{不 reset} \to \text{回報「reflection due 但本輪無可提煉洞見，accum 保留待下輪」}$$

---

$$\delta(\text{reflection-runbook}) = \text{PreCheck（status.due）} \to \text{Sources} \to \text{洞見×2-3（依 memory-create 律）} \to \text{落檔+播種} \to \text{reset（成功時）} + \text{自傳追記（有則記，無則略）} + \text{Desire 檢查（可選）} \mid \text{回報保留（失敗時）}$$
