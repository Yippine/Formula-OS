---
name: info-create
description: info-create
desc-omitted: grammar
argument-hint: "[subject|source] [domain?]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract]
related: [info-read, info-update, info-link, note-read]
type: crud
context-cost: medium
scope: core
---
# Info Create
## 定義
$$\text{InfoCreate} = \text{SubjectDetect} \to \text{PathResolve} \to \text{RecallPredicates} \to \text{FrontmatterGen} \to \text{TripleWrite} \to \text{Confirm}$$
## 規則
$$R_1: \text{一主語一檔}\wedge\text{只轉錄來源已有事實}\;\because\;\text{info 只收可拆 triple 的事實，敘事留 note}\;[\text{自律}]$$
$$R_2: \exists\,slug\to\text{ABORT}+\text{info-update}\;\because\;\text{同主語單一真相，免雙檔矛盾}\;[\text{自律}]$$
$$R_3: \text{AI 提案寫前過 MergePreviewGate}\;\because\;\text{非來源原文不得靜默入帳}\;[\text{自律}]$$
## 架構
$$\text{infos-contract}\;(\text{PredicateLaw/IdentityLaw/TripleLaw})\to\texttt{.ai-core/info/\{domain\}/\{slug\}.info.md}\;；\text{persona\_paths.py}；\text{info-update}$$
## Step 1: SubjectDetect
$$\text{Source} = \text{args}[0] \to \begin{cases} \text{路徑（note／md）} & \to \text{Read} \to \text{轉錄其中屬性／關係事實}，source\_ref = \text{該路徑} \\ \text{主語名} & \to \text{使用者口述事實} \end{cases}$$

$$slug = \text{kebab}(\text{英文／拼音})，\; title = \text{顯示名}，\; domain = \text{args}[1] \mid \text{來源 domain} \mid \text{ContentInfer} \mid \texttt{general}$$

一來源多主語（如一篇 note 記四個人）→ 每主語各建一檔（一檔＝一主語）。
## Step 2: PathResolve
$$\text{Path} = \texttt{.ai-core/info/\{domain\}/\{slug\}.info.md}，\quad \texttt{ls .ai-core/info/} \to \text{domain 優先復用}$$

$$\texttt{ls .ai-core/info/*/\{slug\}.info.md} \ni \text{命中} \to \text{ABORT} + \text{改用 info-update}$$
## Step 3: RecallPredicates（PredicateLaw）
```bash
python3 "$P" predicates   # $P 定位見末節
```

語意相近 predicate 復用既有詞；既有 slug 用 `ls .ai-core/info/*/` 對齊（SlugRefLaw）。
## Step 4: FrontmatterGen（IdentityLaw）
必填 `slug, title, status: active, created, modified, persona`（PersonaTagLaw：使用者本人內容＝`ray`；AI 撰寫＝本窗人格（`python3 "$H/persona_paths.py" current`，`$H` 見檔末〈跨包 hook 定位〉）；舊檔不補，缺欄讀成 `fos`）；選填 `domain`；來源為檔案或 AI 提案 → `source_ref` 必填。
## Step 5: TripleWrite（TripleLaw＋ConfirmLaw）
先讀 `ai-core-contract/references/entity-write.formula.md`，將完整事實檔寫入私有草稿，確認後用 `create` 建檔。
```bash
mkdir -p ".ai-core/info/{domain}" || exit 1
cat << 'FM' > "$draft" || exit 1
---
{frontmatter}
---

{slug} -(是)-> {類別}
-(predicate)-> {object}
FM
python3 "$E" create ".ai-core/info/{domain}/{slug}.info.md" --input "$draft" --apply || exit 1
python3 "$P" check ".ai-core/info/{domain}/{slug}.info.md"   # exit 1 → 修到過才算完成
```

- 同主語用延續行（省略主語）；`##` 標題後首行與換主語時寫完整行；多值一值一行。
- 只轉錄來源已有事實，不擴寫、不推測；來源未定或待核 → `-> 未確認` ／ `-> 未確認:{暫值}`。
- 敘事語氣（評價、感受）留在 note；info 只收可拆成 triple 的事實。
- AI 自主提案（非使用者口述、非來源原文）→ 寫前列出 triple 清單過 MergePreviewGate。
## Step 6: Confirm
```
✅ Info created

Path:     {path}
Slug:     {slug}
Triples:  {N} 行（未確認 {M}）
Source:   {source_ref | "manual"}
```
---
$$\delta(\text{info-create}) = \text{SubjectDetect}(\text{一主語一檔}) \to \text{PathResolve}(\texttt{.ai-core/info/\{domain\}/\{slug\}.info.md},\exists\to\text{info-update}) \to \text{RecallPredicates}(\texttt{predicates}) \to \text{FrontmatterGen}(\neg type) \to \text{TripleWrite}(\text{只轉錄},\text{未確認前綴},\text{AI 提案}\to\text{Gate}) \to \texttt{check} \to \text{Confirm}$$
## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
