---
name: persona-read
description: persona-read
desc-omitted: grammar
argument-hint: [persona-slug | 人物名關鍵字]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [persona-create, persona-sort]
type: crud
context-cost: light
scope: tool
---

# Persona Read
## 定義
$$\text{PersonaRead} = \text{TargetResolve} \to \text{Read}(\text{frontmatter} + \text{神韻}) \to \text{Display} \to \text{Optional}(\text{engine 進場})$$
## 規則
$$R_1:\;\text{Read 唯讀}\;\wedge\;\text{engine 進場僅於使用者明示扮演意圖時}；\;\because\;\text{讀≠扮演，避免 mood 無意汙染}；\;\text{自律（Step 4）}$$
$$R_2:\;\text{無 args}\to\text{委派 persona-sort}；\;\because\;\text{清單 SSOT 在 sort}；\;\text{自律（Step 1）}$$
## 架構
腳本：`emotion_state.py role on`（`$H` 經 xpkg 定位）、`persona-update/scripts/persona_ledger.py show`（中心人格）；委派 `persona-sort`；無自有 hook。
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{Glob}(\texttt{.ai-core/personas/*.formula.md} \cup \texttt{.ai-core/personas/*/PERSONA.md}) \to \text{keyword match}$$

> 中心人格（`personas/hub-{hub}/`）：讀 `PERSONA.md`＋`persona-update/scripts/persona_ledger.py show --hub {hub}`（帳本有效內容）。

$$\text{無 args} \to \text{Delegate}(\text{persona-sort})$$

## Step 2: Read
$$\text{Read}(\text{Target：}\texttt{\{slug\}/PERSONA.md} \mid \texttt{\{slug\}.formula.md}) \to \{\text{frontmatter（機讀）}, \text{性格公式}, \text{神韻（NL，供演繹）}\}$$

## Step 3: Display
```
Persona: {title}  ({slug})
Type:    {type}  |  Status: {status}
PAD 偏移: p={pad_p} a={pad_a} d={pad_d}  |  λ={lambda}  |  ttl_h={ttl_h}

$$性格公式$$

## 神韻
{神韻段全文}
```

## Step 4: Optional 進場
$$\text{使用者意圖} = \text{扮演/進場} \to \text{Bash}(\texttt{python3 "\$H/emotion\_state.py" role on \{slug\}}) \to \text{main session 依神韻段演繹語氣}$$

$$\delta(\text{persona-read}) = \text{TargetResolve}(\text{無 args} \to persona\text{-}sort) \to \text{Read}(\text{frontmatter+神韻}) \to \text{Display} \to \text{Optional}(\texttt{emotion\_state.py role on})$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
