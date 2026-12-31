---
name: info-archive
description: "封存 info 事實檔至 info/archived/。User-only。"
argument-hint: "[domain/slug.info.md | slug]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---
# Info Archive
## 定義
$$\text{InfoArchive} = \text{TargetResolve} \to \text{InboundCheck} \to \text{UserConfirm} \to \text{ArchiveMove} \to \text{Confirm}$$
## 規則
$$R_1: \text{封存前須 InboundCheck 並列出入邊}\wedge\text{UserConfirm}\wedge\text{只搬不刪}（\text{archive}\neq\text{delete}）；\;\because\;\text{封存後引用成懸空 slug，合法但須提示}；\;\text{自律}$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 `info-read` 解析目標，以共用解析器 `refs` 查入邊、`entity_fm.py move` 搬入 `info/archived/{yyMMdd}/`。
## 流程
## Step 1: TargetResolve
$$\text{Target} = \text{args}[0] \mid \text{info-read}(keyword) \mid \text{Ask}$$
## Step 2: InboundCheck
```bash
python3 "$P" refs {slug}      # 檔:行: triple；延續行、中介節點、未確認前綴都認得（$P 定位見末節）
```
命中 → 於 Gate 列出（封存後這些引用成懸空 slug，合法但提示）。
## Step 3: UserConfirm
```
⚠️  即將封存：{path}（被 {N} 條引用）
確認？(y/N)
```
## Step 4: ArchiveMove
先讀 `ai-core-contract/references/entity-write.formula.md`，把下列狀態及日期填入草稿，與 `move` 同次套用。
```bash
mkdir -p ".ai-core/info/archived/{yyMMdd}" && python3 "$E" move "{path}" --to ".ai-core/info/archived/{yyMMdd}/{slug}.info.md" --base "$base" --input "$draft" --apply
```
$$\text{frontmatter}: status \to archived,\; modified \to today；\;\text{Archive} \neq \text{Delete}（\text{triple 全保留，graph.db 下次 rebuild 自動反映}）$$
## Step 5: Confirm
```
✅ Info archived

From: {path}
To:   .ai-core/info/archived/{yyMMdd}/{slug}.info.md
```
---
$$\delta(\text{info-archive}) = \text{TargetResolve} \to \text{InboundCheck}(\texttt{refs}\text{ 入邊}) \to \text{UserConfirm}(\text{user-only}) \to \text{ArchiveMove}(\texttt{info/archived/\{yyMMdd\}/},status{=}archived) \to \text{Confirm}$$
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
