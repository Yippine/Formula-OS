---
name: lessons-ledger
description: "中心人格案例帳：每次糾正存一筆案例（原話＋出處）；同情境第 3 次先升本中心規則帳、兩中心共用才直升 FOS，案例留存。"
argument-hint: "{hub-personal|hub-work} show | add --text 案例 --ref ACS:NNN --quote 原話 | repeat --text 原話"
persona: fos
layer: 1
ledger_type: [lessons, lesson-cases]
user-invocable: true
blocked-by: [ledgers-contract, persona-update]
blocks: []
references: [ledgers-contract, self-management-contract]
related: [hub-scroll-ledger, user-view-ledger, skill-update, entity-mark-observe]
type: tool
context-cost: light
iteration: converge
scope: core
---

# lessons-ledger（中心人格案例帳）
## 定義
$$\text{RuleLayer}=\underbrace{\text{定義}}_{\text{FOS skill／formula}}\;\perp\;\underbrace{\text{案例＋時間戳}}_{\text{本帳}}；\;\text{不變式}=\texttt{self-management-contract/references/hub-invariants.formula.md}（\text{rules 帳已封存}）$$
## 規則
$$R_1:\;\text{CaseLaw}:\;\text{使用者警告／不滿／糾正}\to\text{一筆案例}\{\text{當時錯在哪一句},\;ref{=}\{acs\}{:}\{NNN\},\;quote{=}\text{原話逐字},\;since\}\;\in\;\texttt{lesson-cases}\;\text{流水帳}；\;\neg\text{一案例一規則}$$
$$R_2:\;\text{RepeatPromoteLaw}:\;\text{寫入前}\;\texttt{repeat}\to\text{候選舊案例＋命中的規則條目}\to\text{逐條判同情境}\to n=k+1\begin{cases}n<3&\to\text{只記案例（命中條目帶 }\texttt{--rule-ref lessons\#\{id\}}）\\n\ge3\wedge\text{本中心}&\to\text{寫 lessons 規則帳 when→then（Lifecycle：重疊併／衝突取代）}\\n\ge3\wedge\text{兩中心共用}&\to\text{升級工單 iterate}\to\text{hub-invariants 或所屬 FOS skill（ai-core-dream 消化，先斬後奏）}\end{cases}\wedge\text{相關案例標}\;\texttt{promoted\_to}；\;\text{同 }rule\_ref\ge3\text{ 個 ACS}\to\text{A15 升包候選}$$
- 字詞相近≠同情境：`repeat` 只列候選（門檻 0.45），由寫案例的人格逐條看完再數；同一次對話裡的重複說明算 1 次。
- 升格後案例不刪（Archive≠Delete）；h34 仍依每則訊息撈相近 3 條給人格參考（CaseRecallLaw）。
- 與 `hub-scroll-ledger` 的分工：那本記「卷軸 item 給不給你看」的五屬性與不顯示案例；本帳記「中心人格做事被你糾正」的案例。兩本都照「第 3 次升級」：卷軸看 observe 次數，本帳看同情境案例數。
## 架構
> 型別＝`ledgers-contract/references/catalog/lessons.yaml`（規則帳，只剩 lessons 段，budget 只管規則）＋`catalog/lesson-cases.yaml`（案例流水帳，kind log、永久保留＝稽核軌跡）（結構 SSOT，本檔不抄欄位）；實例＝`personas/{hub-personal|hub-work}/ledgers/lessons.yaml`＋`lesson-cases.ndjson`（KindLaw 拆本：規則帳不收案例）；寫入恆經 `persona_ledger.py`（引擎鎖、驗證、CHANGELOG）。
### 六原子
| 原子 | 做法 |
|---|---|
| create | 首次 `append` 寫時建檔（lessons：L6 同名律複製 fos 預設；lesson-cases：引擎 append 自動建 ndjson） |
| read | `persona_ledger.py show --block lessons`；h34 每窗注入 lessons 段；案例＝`ledger-read {hub}:lesson-cases`，h34 ⑧ 依本則撈 3 條 |
| update | `append`（新案例，只追加）；升格／改錯＝追加新列或 `undo --op`（流水帳不原地改） |
| archive | 人格封存時整本隨行；條目只 `expire` 不刪 |
| link | 案例 `ref` → 原話 turn；`promoted_to` → 定義檔路徑 |
| sort | `lessons_repeat.py` 依相近度排候選 |
## 流程
### 執行
```bash
xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; W=$(xpkg persona-update scripts/persona_ledger.py) || exit 3   # persona-update 在 tool-persona 包（XpkgSh v1）
python3 "${CLAUDE_SKILL_DIR}/scripts/lessons_repeat.py" --persona {hub} --text "{原話}"                         # 1 先數第幾次
python3 "${CLAUDE_SKILL_DIR}/scripts/lessons_ladder.py" run [--apply]                                         # 升級梯執行器：同情境第 3 案自動寫規則帳／開升級工單（心跳 pulse.py 每 6h 自跑；分群靠案例 v.when／v.same_as）
python3 "$W" append --hub {personal|work} --block lessons --section cases --text "{當時錯在哪}" --ref {acs}:{NNN} --quote "{原話}" [--when "{情境鍵}"] [--same-as C{n}] [--rule-ref lessons#{id}]   # 2 記案例（轉寫 lesson-cases 流水帳，id C{n}；when 必填，省略則自動比對規則 when／相近舊案例／摘要生成並提示，同 when 舊案例自動帶 same_as；命中既有條目帶 rule_ref）
python3 "$W" show --hub {personal|work} --block lessons                                                         # 讀
```

$$\delta(\text{lessons-ledger})=\text{repeat}(\text{數第幾次}\cup\text{命中條目})\to\text{append lesson-cases}(ref{+}quote{+}rule\_ref)\to(n\ge3\Rightarrow\text{規則帳}\vee\text{FOS 定義}\wedge promoted\_to)$$
