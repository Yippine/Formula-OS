---
name: info-update
description: info-update
desc-omitted: grammar
argument-hint: "[slug|filepath] [triple-add|triple-fix|frontmatter]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract]
related: [info-create, info-read]
type: crud
context-cost: medium
scope: core
---
# Info Update
## 定義
$$\text{InfoUpdate} = \text{TargetResolve} \to \text{Read} \to \text{ModeDetect} \to \text{RecallPredicates?} \to \text{MergeWrite} \to \text{Confirm}$$
## 規則
$$R_1: \text{同 subject+predicate 語意衝突先問，不並存矛盾}\;\because\;\text{info 為單一真相帳}\;[\text{自律}]$$
$$R_2: \text{三模式皆}\;modified=today\wedge source\_ref\;\text{只增不刪}\;\because\;\text{溯源鏈不可斷}\;[\text{自律}]$$
$$R_3: \text{AI 提案先列 diff 過 MergePreviewGate}\;\because\;\text{非使用者口述不得靜默改帳}\;[\text{自律}]$$
## 架構
$$\text{infos-contract}；\texttt{.ai-core/info/**/*.info.md}；\text{info-read}；\text{info-create}$$
## Step 1: TargetResolve
$$\text{Target} = \text{args}[0] \mid \text{info-read}(keyword) \mid \text{Ask}；\;\sim\exists \to \text{改用 info-create}$$
## Step 2: Read
先讀 `ai-core-contract/references/entity-write.formula.md`，以快照建立草稿。第 5 步通過原有檢查後，同路徑用 `replace`，跨 domain 用 `move --to 新路徑 --input 完整草稿`，再驗新路徑。
$$\text{Read}(\text{target}) \;\&\; \text{Bash:stat}(\text{target})$$
## Step 3: ModeDetect
$$\text{Mode} = \begin{cases} \texttt{triple-add} & \text{新增事實／補關係} \\ \texttt{triple-fix} & \text{更正、確認未確認項（去「未確認」前綴）} \\ \texttt{frontmatter} & \text{補身份欄、改 domain（domain 變更連帶 move）} \end{cases}；\;\text{不明} \to \text{Ask}$$
## Step 4: RecallPredicates（triple-add only，同 info-create Step 3）
## Step 5: MergeWrite
- `triple-add`：追加至草稿 Body 末尾（或對應 `##` 小節末），主語與上一條相同才可用延續行，否則寫完整行；同 subject＋predicate 已有值且語意衝突 → 先問保留哪條，不並存矛盾。
- `triple-fix`：在草稿精準替換舊行；改或刪的是「完整行」且下一行是延續行 → 先把主語補到下一行，否則後面的事實會掛到別的主語；使用者確認未確認項 → `-> 未確認:{暫值}` 改為 `-> {確認值}`，對應 `#q{n} -(狀態)->` 同步改 `已答／定案`。
- `frontmatter`：原欄位保留＋補缺；`source_ref` 只增不刪；禁寫內容屬性。
- 三模式皆 `modified = today`；AI 自主提案（非使用者口述）→ 先列 diff 過 MergePreviewGate。
- 寫後 `python3 "$P" check "{path}"` 須 exit 0（$P 定位見末節）。
## Step 6: Confirm
```
✅ Info updated

File:   {path}
Mode:   {mode}
Diff:   +{N} / ~{M} 行（剩未確認 {K}）
```
---
$$\delta(\text{info-update}) = \text{TargetResolve} \to \text{Read}\|\text{Stat} \to \text{ModeDetect}(\text{add}|\text{fix}|\text{frontmatter}) \to \text{RecallPredicates}?(\text{add}) \to \text{MergeWrite}(\neg\text{矛盾並存},\text{未確認}\to\text{確認值},source\_ref\;\text{只增},\text{AI 提案}\to\text{Gate},modified{=}today) \to \texttt{check} \to \text{Confirm}$$
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
