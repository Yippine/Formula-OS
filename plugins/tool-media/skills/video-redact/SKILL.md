---
name: video-redact
description: "錄屏／截圖機敏資訊 OCR 偵測→自動馬賽克；遮不掉判重錄。Trigger: 馬賽克, 遮罩, 打碼, 錄屏去機敏"
argument-hint: "<video|image|dir>... [--every 0.5] [--extra a,b] [--dry-run] [--out DIR] | --text-layer <dir|file>..."
layer: 5
user-invocable: true
type: tool
context-cost: light
blocked-by: []
blocks: []
references: []
related: [video-create, video-rough-cut, demo-video-record, video-assets, note-from-pdf]
scope: tool
---

# video-redact
## 定義
$$\text{Redact}=\text{Scan}(\text{OCR 抽幀}\mid\text{文字層})\to\text{Match}(\text{SecretHygiene 類別})\to\text{Judge}(clean\mid masked\mid redo)\to\text{Mask}(\text{金鑰類實心塊}\oplus\text{其餘馬賽克})\to\texttt{\{stem\}.redacted.*}+\texttt{\{stem\}.redact.json}$$
## 規則
> 教學片的錄屏、截圖常不小心拍到金鑰、`.env`、email、本機帳號路徑。本 skill 先掃再遮；遮了會看不懂的，直接請使用者重錄。`video-create` 匯入錄屏／截圖時主動呼叫（RedactLaw）；其他 skill（`video-rough-cut`、`demo-video-record`）與單張截圖也可直接用。

$$\neg\{\text{命中真值寫進報告、turn、log 或對話},\;verdict=redo\text{ 仍硬遮後入片},\;\text{金鑰類用模糊或馬賽克代替實心塊}\}$$

$$\delta(\text{video-redact})=\text{Scan}(\text{RapidOCR 抽幀}\mid\text{text-layer})\to\text{Match}(api\_key,token,password,env,long\_secret,email,user\_path,phone,extra)\to\text{Judge}(redo\Leftarrow\text{面積}>25\%\vee\text{金鑰行}>8)\to\text{Mask}(\text{實心}\oplus\text{馬賽克})\to\text{人眼複查}$$
## 架構
腳本＝`scripts/redact.py`、`scripts/resgate_client.py`
## 流程
## Step 1: Scan
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/redact.py <檔或目錄>... [--every 0.5] [--extra 帳號,內部專案名] [--out DIR]
python3 ${CLAUDE_SKILL_DIR}/scripts/redact.py --text-layer <comp 目錄|字幕|腳本>   # 原始檔文字層：只報不改
```

$$\text{OCR}=\text{RapidOCR PP-OCRv5}\;(\texttt{note-from-pdf/scripts/ocr\_engines.py}，\text{venv}=\texttt{\textasciitilde/.cache/ai-core/ocr/venv}，\text{缺}\Rightarrow\texttt{ocr\_setup.sh})；\;\text{影片每 }every\text{ 秒抽一幀，畫面未變沿用上次結果}$$

## Step 2: Match（類別＝SecretHygiene）
| 類別 | 例 | 遮法 |
|---|---|---|
| api_key／token | `sk-…`、`AKIA…`、`AIza…`、`ghp_…`、`hf_…`、`xox?-…`、JWT | 從命中處遮到行尾，實心色塊 |
| password | `password=`、`secret:`、`client_secret`、`acme_key_*`、`密碼：` | 同上 |
| env | `.env` 行 `KEY=value`（文字層只看 `.env*`、`*.env` 檔） | 同上 |
| long_secret | ≥32 字、大小寫＋數字混合、非純 hex、非 URL 片段 | 同上 |
| email／phone | `a@b.com`、`09xx-xxx-xxx` | 只遮命中段，馬賽克 |
| user_path | `/home/{名}/`、`C:\Users\{名}\`、`/Users/{名}/` | 只遮使用者名，馬賽克 |
| extra | `--extra` 指定的字（帳號、客戶名） | 只遮命中段，馬賽克 |

> 金鑰類用實心塊而非馬賽克：短字串的馬賽克可被還原。報告只寫前 3 字＋`****`，真值不落檔（SecretHygiene）。

## Step 3: Judge
$$verdict=\begin{cases}redo & \exists\text{幀：遮罩面積}>\texttt{--max-area}(25\%)\;\vee\;\text{同畫面金鑰類行數}>\texttt{--max-secret-boxes}(8)\\ masked & \text{有命中且皆可遮}\\ clean & \text{無命中}\end{cases}；\;exit=\begin{cases}0 & clean\mid masked\\2 & redo\mid text\text{-}hit\\1 & \text{錯誤或沒掃完（0 幀、解碼失敗、讀不到檔、目錄無媒體）}\end{cases}$$

- **redo**：不產遮罩檔；把 `redo_reasons`（第幾秒、為什麼）轉給使用者，請他開乾淨的示範專案重錄。
- **masked**：用 `{stem}.redacted.*` 取代原檔入帳（`video-assets ledger.py add`）；原檔不進成片。
- 同名輸入（`a.png` 與 `a.jpg`）：第二個的產物改用完整檔名 `a.png.redact.json`，以輸出 JSON 的 `output` 為準。
- 文字層命中：改原始檔（換假值，例 `sk-TEST-XXXX`），不是打碼。

## Step 4: 人眼複查
OCR 可能漏掉短於取樣間隔、一閃而過或模糊／斜體字。AI 抽 `redact.json` 命中時間點附近的幀看一次；交成片時提醒「錄屏段請再掃一眼」。
