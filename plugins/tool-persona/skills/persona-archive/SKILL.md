---
name: persona-archive
description: "封存 persona 至 personas/archived/。Archive ≠ Delete。User-only。"
argument-hint: [persona-slug | 關鍵字]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: []
type: crud
context-cost: light
destructive: true
scope: tool
---

# Persona Archive
## 定義
$$\text{PersonaArchive} = \text{TargetResolve} \to \text{ArchiveGuard} \to \text{UserConfirm} \to \text{ArchiveMove} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Archive}\neq\text{Delete}：\text{搬到 }\texttt{personas/archived/}\;\wedge\;status=archived；\;\because\;\text{可逆保全}；\;\text{執 }\texttt{persona\_archive.py}$$
$$R_2:\;\text{UserConfirm 未確認恆中止}；\;\because\;\text{封存改變可見清單，屬使用者決定}；\;\text{自律（Step 2）}$$
$$R_3:\;\text{ArchiveGuard}：class\in\{fos,user\}\vee\text{中心本體人格而該中心未封存}\vee\text{仍被當成座位}\vee\text{封存處撞名}\vee\text{原本被 git 忽略的檔搬後變成不忽略}\Rightarrow\text{拒絕且不動任何檔；}\neg\text{改用手動 }\texttt{mv}\text{ 繞過}；\;\because\;\text{搬走會讓系統或中心失去人格，或讓金鑰進版控}；\;\text{執 }\texttt{persona\_archive.py}$$
## 架構
| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `scripts/persona_archive.py` | 檢查＋搬移一支做完；預設只預覽 |
| 上游 | `persona-read` | 關鍵字解析成 slug |
| 產物 | `.ai-core/personas/archived/` | 與原名相同 |
## Step 1: TargetResolve
$$slug = \text{args} \mid \text{persona-read}(\text{keyword}) \mid \text{Ask}$$

$$\text{Target}(slug)=\{\texttt{\{slug\}/}（\text{hub 類，本體＝}\texttt{PERSONA.md}）,\;\texttt{\{slug\}.formula.md}（\text{play 類}）\}\cap\text{實際存在者}；\;\text{兩者都在（單檔人格另有同名帳本目錄）}\to\text{一併封存}$$

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/persona_archive.py" {slug}
```

`refused` → 把 `reason` 用白話回報後停止；`preview` → 進 Step 2。

## Step 2: UserConfirm
```
⚠️  即將封存：{moves 逐行列出}
確認？(y/N)
```

## Step 3: ArchiveMove
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/persona_archive.py" {slug} --apply
```

## Step 4: Confirm
```
✅ Persona archived

{moves 逐行：原位置 → 封存位置}
```

$$\delta(\text{persona-archive}) = \text{TargetResolve} \to \text{ArchiveGuard}(\text{預覽}) \to \text{UserConfirm} \to \text{ArchiveMove}(\texttt{archived/},\; status=archived)$$
