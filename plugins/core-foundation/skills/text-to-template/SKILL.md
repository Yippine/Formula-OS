---
name: text-to-template
description: "文字模板唯一套用入口：/text-to-template {x} {input} 依 {x}-template 寫出並檢查（turn、plain、formula…）。Trigger: 套模板"
argument-hint: "{x} (--acs {acs} | --in {檔} | --stdin) [--draft {草稿}] [--out {路徑}] [--variant {變體}]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract]
related: [turn-template, hub-turn-template, plain-template, hub-plain-template, scroll-template, hub-scroll-template, send-template, chat-template, note-template, formula-template, dsl-template, daily-review-template]
type: conversion
context-cost: light
iteration: converge
scope: core
---

# text-to-template
## 定義
$$\text{TextToTemplate}(x,\,in)=\text{依}\;\texttt{\{x\}-template}\;\text{把}\;in\in inputs_x\;\text{寫出、檢查、落檔}$$
## 規則
$$R_1\;(\text{SingleEntryLaw，templates-contract}):\;\text{新增模板只要建}\;\texttt{\{x\}-template}，\text{本入口自動可用}；\;\text{各模板規則只在}\;\texttt{\{x\}-template/template.yaml}，\neg\text{寫死在本 skill}；\;\neg\text{另建}\;\texttt{/text-to-\{x\}}\;\text{別名或捷徑}$$
$$R_2\;(\text{CoverLaw}):\;\neg\text{重寫已有 plain 的 turn}$$
> 白話入口與首頁分流依 `sessions-contract/references/plain-flow.formula.md`。舊卷軸模式，`plain`／`scroll` 帶 `--acs` 遇中心 ACS 自動改用 `hub-plain`／`hub-scroll`；使用者不必手動呼叫，需要時仍可。

`$T`＝`python3 "${CLAUDE_SKILL_DIR}/scripts/text_to_template.py"`

### 退出碼
$$\text{exit}\;0\;\text{成功}｜2\;\text{參數或檢查器缺（舊版包）}｜3\;\text{模板或來源不存在}｜4\;\text{lint 違規}｜5\;\text{須經 writer}｜6\;\text{目標已存在}$$

$$\delta(\text{text-to-template})=\text{Resolve}\to\text{Input}\to\text{Render}(ai\mid script)\to\text{Lint}(\texttt{template\_lint})\to\text{Write}(writer\succ\texttt{--out})\to\text{Post}$$
## 架構
腳本＝`scripts/text_to_template.py`；模板規則＝`{x}-template/template.yaml`；契約／依賴＝templates-contract、sessions-contract
## 流程
1. **Resolve**：`$T resolve {x} [--variant V]` → 讀回傳的 `skill_md`（規格：讀者、骨架、寫法規則、反例、自檢）；回傳有 `flow_path` → 再讀它（模板以外的流程：ACS 認領缺口、callback、讀圖、落檔與回報句；plain／hub-plain＝`sessions-contract/references/plain-flow.formula.md`），`writer_path`＝writer 的實際腳本（流程文件中的 `$SV`）；查無 → exit 3 並列出現有模板（`$T list`），停。
2. **Input**：`$T input {x} --acs {acs}｜--in {檔}｜--stdin` → 來源路徑；舊卷軸模式的 `--acs` 依 CoverLaw 回 `uncovered_recent`（最近 20 輪內尚無 plain 的 ai turn；已有 plain 的不重寫）。輸入型不在模板 `inputs` → exit 2。
3. **Render**：
   - `render: ai`（turn、hub-turn、plain、hub-plain、chat、note、formula、dsl）：照 `skill_md` 骨架與寫法規則把來源寫成草稿檔（放 `$CLAUDE_JOB_DIR/tmp/`，無則 `/tmp/`；檔名帶唯一後綴，不寫 repo `tmp/`）。`hub-plain` 先跑 `hub_render.py {中心} --turn N`（cp 子卡欄位＋六類排序），模型只補 `needs_plain`／`own_lines`（舊卷軸模式，見 flow §〇）。
   - `render: script`（scroll、hub-scroll、send、daily-review）：不經模型，直接呼叫回傳的 `writer`（`apply` 未給 `--draft` 時回 `use-writer`，exit 5）。
4. **Lint**：`$T apply {x} --in {來源} --draft {草稿}` → 以同一支 `template_lint.py`（h23 也是它）強制套模板 `{x}` 檢查；違規（exit 4）→ 依提示自修一次重跑，仍違規 → 回報違規清單。
5. **Write**：
   - 模板宣告 `writer`（turn／hub-turn＝`turn-write`、plain／hub-plain＝`plain-write`、send＝`send`）→ ACS 內一律經 writer 落檔（直寫回 exit 5；h24／t1_lint 照舊擋）；禁繞過 writer 直寫 ACS 內的 turn／plain（`--out` 指向 `.ai-core/sessions/` 會被拒）。
   - 無 writer 或目標在 ACS 外 → `--out {路徑}`；目標已存在 → exit 6，確認要覆寫才加 `--force`。
6. **Post**：依 `post` 自動串接；`readable`＝`text-to-readable/scripts/text_to_readable.py {檔}` 就地排版（只換行不改字、保留 frontmatter）；找不到工具只出 stderr 提示、不擋。
7. **Confirm**：回報 `result`＋落檔路徑（session-mode 窗依 chat-template 只列指標）。
