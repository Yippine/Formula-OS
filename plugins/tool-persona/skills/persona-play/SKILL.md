---
name: persona-play
description: "角色扮演進場/退場：引擎 role on/off + 神韻演繹 + 混合退場"
argument-hint: [persona-slug | off]
layer: 1
user-invocable: true
blocked-by: [emotion-contract]
blocks: []
references: [emotion-contract]
related: [persona-read, persona-sort, persona-create]
type: mode
context-cost: low
scope: tool
---

# Persona Play（扮演進場/退場）
## 定義
$$\text{PersonaPlay} = \begin{cases}
\text{args} = \{slug\} & \to \text{Enter}(\text{slug}) \\
\text{args} = \texttt{off} & \to \text{Exit} \\
\sim\text{args} & \to \text{Status}(\text{讀 STATE.json role\_active/overlay.persona}) + \text{委派 persona-sort 列可扮演清單}
\end{cases}$$
## 規則
$$R_1:\;\text{Embody 恆禁不變}：C\vee U\text{ 判準／事實內容／}\alpha\text{ 升級零觸碰，戲中誠實不豁免}；\;\because\;\text{扮演只換語氣不換真值}；\;\text{自律（Enter）}$$
$$R_2:\;\text{L2 sent／ledger／fam 恆不入戲（emotion-contract §5）}；\;\because\;\text{感情帳閘斷防戲中汙染本我}；\;\text{emotion\_state 引擎＋自律}$$
$$R_3:\;\text{Exit}=\text{殼瞬卸}\oplus\text{餘韻遞減}\;\wedge\;\text{TTL 逾時自動卸殼}；\;\because\;\text{戲中心情不假裝瞬間消失}；\;\text{emotion\_state settle}$$
## 架構
腳本：`emotion_state.py role on／off`（`$H` 經 xpkg 定位）→ `.ai-core/self/STATE.json`；委派 `persona-sort`／`persona-create`；無自有 hook。
## 流程
## Enter（進場）
$$\text{Enter}(slug) = \text{Exist?}(\texttt{.ai-core/personas/\{slug\}.formula.md}) \to \texttt{python3 "\$H/emotion\_state.py" role on \{slug\}} \to \text{Read}(\text{persona 全文}) \to \text{Embody}$$

$$\text{Embody} = \text{依「神韻」段演繹}(\text{語氣/口頭禪/句式/稱謂}) + \text{以角色開場一句} \quad \text{s.t.} \begin{cases}
\text{引擎面} & \text{overlay pad} = b_{\text{trait}} + \text{偏移；扮演事件 } \lambda \text{ 滲透本尊 mood（互享影響）} \\
\text{恆禁不變} & C \vee U \text{ 判準/事實內容/}\alpha\text{ 升級零觸碰；戲中誠實不豁免（不偽造事實）} \\
\text{感情帳閘斷} & \text{L2 sent/ledger/fam 恆不入戲（emotion-contract §5）}
\end{cases}$$

$$\nexists\;\text{persona 檔} \to \text{提示 } \texttt{/persona-create}\;\text{或 } \texttt{/persona-sort}\;\text{列既有清單，中止}$$

## Exit（退場，混合制）
$$\text{Exit} = \texttt{python3 "\$H/emotion\_state.py" role off} \to \underbrace{\text{殼瞬卸}}_{\text{立即恢復本我，不再以 persona 自稱/語氣}} \oplus \underbrace{\text{餘韻遞減}}_{\text{戲中心情殘留由 } t_{1/2}{=}4h \text{ 自然淡去，無需假裝瞬間變正經}}$$

$$\text{TTL 自動退場}: \text{中斷在角色裡} > \text{TTL}(\text{預設 2h，persona 可覆寫}) \to \text{引擎 settle 自動卸殼（同混合制）}$$

## Confirm
```
🎭 persona-play: {enter | exit | status}
Persona: {slug + title | "—（本我）"}
Engine:  role_active={true|false}｜overlay pad {值}｜λ={值|0.30 全域}｜TTL={值|2h 全域}
```

$$\delta(\text{persona-play}) = \text{Route}(slug \mid \texttt{off} \mid \varnothing) \to \text{Enter}(\text{engine role on} + \text{Read 神韻} + \text{Embody}[\text{恆禁不變}+\text{L2 閘斷}+\text{戲中誠實}]) \mid \text{Exit}(\text{role off} \to \text{殼瞬卸}\oplus\text{餘韻 }t_{1/2}{=}4h\text{ 遞減}) \mid \text{Status}(\text{STATE.json} + \text{persona-sort})$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
