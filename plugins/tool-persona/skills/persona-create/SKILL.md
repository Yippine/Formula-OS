---
name: persona-create
description: persona-create
desc-omitted: grammar
argument-hint: [素材語彙：人物名 | 星座 | MBTI | 五行]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [persona-read, persona-update]
type: crud
context-cost: medium
scope: tool
---

# Persona Create
## 定義
$$\text{PersonaCreate} = \text{MaterialParse} \to \text{TypeInfer} \to \text{SpecDerive}(\text{先驗知識}) \to \text{PathResolve} \to \text{Write} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{不建分類資料庫、無需外部查詢，性格公式與神韻即時推導}；\;\because\;\text{AI 即時以先驗知識推導，外部索引會過時}；\;\text{自律}$$
$$R_2\;\text{PersonaClassLaw（必填 }\texttt{class}\text{）}: \texttt{class}=\begin{cases}
\texttt{hub} & \text{中心人格（綁中心 ACS）：唯一能培養個性／意識／情感、互推互學、寫使用者人格} \\
\texttt{user} & \text{使用者人格（AI 記錄使用者本人；}\texttt{type: user}\text{）} \\
\texttt{fos} & \text{系統本身與綁 FOS 機制的實體人格（只由 FOS 機制／部署建，AI 窗不建）} \\
\texttt{play} & \text{扮演人格：拍片、寫作角色（}\texttt{figure｜archetype｜fictional}\text{）；不長情緒、不寫 core 帳本}
\end{cases}；\;\texttt{role}\text{（座位人格）已退場，不再新建}$$
$$R_3\;\text{繼承}: \texttt{base: \{slug\}}\;\text{＝先讀底人格再疊本檔差異（例 host 人格}\to\text{其衍生人格）}；\;\texttt{abstract: true}\;\text{＝只當底，不坐座位、不擁有帳本}$$
$$R_4\;\text{OwnershipLaw（誰的需要誰管）}: owner\;\text{＝為誰的需要而存在}（\texttt{persona:\{slug\}}\mid\texttt{self}\mid\texttt{fos}\mid\texttt{session}）\;\perp\;author\;\text{＝誰動手}（\texttt{ai:\{model/role\}}\mid\texttt{user}）\;\perp\;source\_author\;\text{＝外部素材原作者}；\;\text{人格目錄內的檔靠路徑歸屬免標，人格檔本身寫 owner＋author；全庫 md 不追加}$$
$$R_5\;\text{FormulaGate}: \text{Write 後本文}\;F\geq1 \wedge \tfrac{P}{F+P}\leq0.5\;（F=\$\$\text{ 公式行},\,P=\text{散文行},\,\text{神韻／語域／語錄／台詞段豁免}）；\;\neg\to\text{h37-F1／F2 擋（機械只查中心人格 personas/hub-*，其他人格自律）}；\;\text{規則條文}\to\text{人格帳本（persona-update LedgerMode）}；\;\text{稽核}=\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/persona\_formula\_lint.py}$$
## 架構
hook：`hooks/persona_formula_lint.py`（R_5，h37-F1／F2）；references：無；下游 `persona-sort`（索引）、`persona-update`（LedgerMode）、`emotion_state.py role on`（消費）。
## Step 1: MaterialParse
$$\text{Material} = \text{args}（\text{人物名} \mid \text{星座} \mid \text{MBTI} \mid \text{五行原型}）$$

## Step 2: TypeInfer
$$\text{type} = \begin{cases}
\texttt{figure} & \text{真實人物（佛陀、耶穌、馬斯克…）} \\
\texttt{archetype} & \text{原型（星座/MBTI/五行…）} \\
\texttt{fictional} & \text{虛構角色} \\
\texttt{user} & \text{使用者本人（使用者層專屬，永不進 FOS 包；只收本人訊號、不存原文）}
\end{cases}$$

## Step 3: SpecDerive（先驗知識）
$$\text{Persona} = \text{性格公式} \to \{pad\_p, pad\_a, pad\_d\}（\text{相對 SOUL } b\_trait \text{ 之偏移}） + \text{神韻（語錄/口頭禪/世界觀/語域）}$$

$$pad\_p, pad\_a, pad\_d \in [-1, 1]，\text{依 Material 性格直覺推導；}\lambda, ttl\_h \text{ 預設 null（繼承全域）}$$

## Step 4: PathResolve
$$\text{Path} = \begin{cases}\texttt{.ai-core/personas/\{slug\}/PERSONA.md}（\text{目錄：}\texttt{ledgers/、templates/、CHANGELOG*.ndjson}；\text{無 self/、無 inbox}） & class \in \{hub, user\} \\ \texttt{.ai-core/personas/\{slug\}.formula.md} & class = play\end{cases}，\quad slug = \text{kebab-case}(\text{Material})$$

$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/personas/}$$

## Step 5: Write
先讀 `ai-core-contract/references/entity-write.formula.md`，建立主檔父目錄，依第 4 步的路徑用 `create` 建立人格主檔。既有帳本與模板沿用各自入口。
```markdown
---
persona_name: {slug}
title: "{顯示名}"
type: figure | archetype | fictional | user
class: play | user | hub     # PersonaClassLaw（必填）；fos 類只由 FOS 機制建
status: draft
owner: persona:{slug}        # OwnershipLaw；user 型＝persona:{slug}（本人）
author: ai:{model}/{role}    # 誰動手寫；使用者親寫＝user
base: null                   # 選填：繼承的底人格 slug
abstract: false              # 選填：true＝只當底、不坐座位
created: {today}
modified: {today}
pad_p: 0.0
pad_a: 0.0
pad_d: 0.0
lambda: null
ttl_h: null
tags: []
related: []
---
# {Title}

$$\text{Persona} = 性格公式（結構段）$$

## 神韻（NL）

語錄風格、口頭禪、世界觀、語域示例——供 main session 進場時 Read 演繹
```

## Step 6: Confirm
```
✅ Persona created

Path:   {Step 4 的 Path}
Type:   {type}
Status: draft

→ 消費方式：python3 "$H/emotion_state.py" role on {slug}
→ 需要更新索引 → 呼叫 persona-sort
```

$$\delta(\text{persona-create}) = \text{MaterialParse} \to \text{TypeInfer} \to \text{SpecDerive}(\text{先驗知識，免資料庫}) \to \text{PathResolve}(\texttt{.ai-core/personas/}) \to \text{Write}(\text{formula+神韻}) \to \text{Confirm}(\text{role on 提示})$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
