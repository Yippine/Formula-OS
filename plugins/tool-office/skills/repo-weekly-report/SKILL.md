---
name: repo-weekly-report
description: "Repo 每週進度報告 PDF（給主管）：操作手冊＋視窗截圖（禁長截圖）、亮點、進度、剩餘人日、開發者待裁；只寫事實，週戳不覆蓋。"
argument-hint: "[--week YYYY-MM-DD] [-t {task} | -p {project}]"
user-invocable: true
layer: 5
type: tool
context-cost: heavy
blocked-by: []
blocks: []
references: [note-to-pdf, browser-verify, task-read]
related: [report-weekly]
scope: tool
---

# Repo Weekly Report
## 定義
$$\text{RepoWeeklyReport}=\text{Ctx}\to\text{Collect}\to\text{Shots}\to\text{MdWrite}\to\text{Gate}(\texttt{weekly\_gate.py shots＋text})\to\texttt{/note-to-pdf --template brief}\to\text{Deliver}$$
## 規則
$$R_1:\;\text{Gate 任一 exit 1}\Rightarrow\text{不出 PDF}；\;∵\;\text{防未驗證交付}；\;\text{執行者：Step 4.5 Gate}$$

## 架構
scripts：`weekly_ctx.py`、`weekly_gate.py`；連線：note-to-pdf、browser-verify、task-read。

## Step 1: Ctx（機械段）

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/weekly_ctx.py" --repo . [--week YYYY-MM-DD] [--task slug|--project slug]
```

$$\text{輸出}=\{week(\text{週一..週日}),\,where,\,md,\,pdf,\,images\_dir,\,commits[],\,tasks\}；\;\text{Where}=\text{指定}\succ\text{綁定 task（prod 卡優先）}\succ\text{project}\succ\text{notes:work}\succ\text{repo docs}$$
$$\text{NoOverwrite}：\text{檔名}=\texttt{\{週一 yyMMdd\}\_週進度報告}\;；\text{已存在（含同週重跑）}\to\texttt{-2、-3}；\;\neg\text{覆蓋舊週報}$$

## Step 2: Collect（回溯本週）

$$\text{來源}=commits(\text{本週})\cup\text{TASKLIST 狀態}\cup\text{本週 develop turns（含 ⊢ 待裁／⊢ 你）}\cup\text{task／project 計畫書}\cup\text{既有操作手冊（docs／references）}$$

## Step 3: Shots（系統真截圖，視窗截圖）

$$\text{每個主要頁面}\to\text{browser-verify 真瀏覽器截圖}\to images\_dir/\texttt{NN-頁名.png}；\;\text{既有新截圖可沿用}；\;\text{拍不到}\to\text{報告註明「缺圖：原因」}，\neg\text{假圖}（\neg\text{無截圖卻寫「如圖」},\neg\text{示意圖冒充系統截圖}）$$
$$\text{ViewportShotLaw}：\texttt{full\_page=False}（\neg\texttt{full\_page=True}，\text{手機版直式長圖}\;\neg\text{進 PDF}；\because\text{放不進頁面}）；\;\text{電腦版 viewport 1440×900}，\text{手機版 390×844}；\;\text{長頁面}\to\text{捲到關鍵區段另拍（每頁}\le 3\text{ 張，首屏優先）}，\neg\text{整頁長截圖}；\;\text{手機版}\le 3\text{ 段，由 gate 橫排成一張寬圖}$$

## Step 3.5: Login（手冊第一步）

$$\text{Frappe}\Leftarrow\exists\{\texttt{apps/},\texttt{docker-compose*.yml}\ni bench\}；\;\text{找}\;\texttt{.env}\;（\texttt{platform/.env}、\texttt{deploy/.env}、\text{根 .env}）\text{的}\;SITE\_NAME、ADMIN\_PASSWORD、\texttt{*\_DEMO\_USER\_PASSWORD}\;\text{變數名（只讀鍵名，}\neg\text{讀值）}$$
$$\text{PDF ③}：\text{網址＋帳號（Frappe 預設 Administrator＋示範帳號）＋角色說明＋「密碼存放：正式機 \{repo\}/\{env 路徑\} 的 ADMIN\_PASSWORD」}；\;\textbf{密碼值}\;\neg\text{進 PDF}$$
$$\text{PDF ⑤（僅開發者看）}：\text{可複製指令（正式機該 repo 根目錄執行）}\;\texttt{grep '\textasciicircum ADMIN\_PASSWORD=' \{env 路徑\}}\;（\neg\texttt{cat}\text{ 整檔）}；\;\text{找不到 .env}\vee\neg\text{Frappe}\to\text{「待確認登入方式」，不阻擋出報告}$$

## Step 4: MdWrite（一份 md，brief 版要求 md 本身夾帶圖片，相對路徑引用 images\_dir）

| 段 | 內容 |
|---|---|
| ① 本週進度 | 週區間；項目數 完成／總數；本週完成了什麼（3–6 條） |
| ② 頁面與功能亮點 | 有哪些頁面、每頁一句功能；本週亮點（展示重點） |
| ③ 使用操作手冊 | 網址＋怎麼登入（帳號類型，密碼不寫）→ 每頁一個 `### 頁名`：截圖＋步驟 1-2-3（brief 版自動整段不拆頁、一頁兩段） |
| ④ 剩餘工作與人日 | 未完成項逐條＋粗估人日範圍（例 0.5–1）＋合計 |
| ⑤ 開發者專用 | 標題寫「僅開發者看，報告時略過」：待裁（附 rec）、待辦、風險；開發者待裁待辦只放本段，不混入正文 |

$$\text{口徑}：\text{通用、願景式；日期寫範圍、數量寫量級；只寫現在採用什麼，}\neg\text{改版史／技術調校細節}；\;\text{對外框架名稱依該 repo 既有口徑（如 demo-projectCore Framework）}；\;\text{SecretHygiene：密碼、token 一律不寫}$$

## Step 4.5: Gate（出 PDF 前必跑，任一 exit 1 不出 PDF）

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/weekly_gate.py" shots {images_dir} --fix --md {md} [--max-seg 1..3]
python3 "${CLAUDE_SKILL_DIR}/scripts/weekly_gate.py" text {md}
```

$$\text{shots}：\text{電腦版 高}>\text{寬}\times0.95 \vee \text{手機版 高}>\text{寬}\times2.3 = \text{長截圖}\to\texttt{--fix}：\text{電腦版切 16:10 段保留前 N 段（預設 1＝首屏，續段自動補圖行）}，\text{手機版前 3 段橫排拼圖}；\;\text{空白段略過}$$
$$\text{FactOnlyLaw}：\text{使用者原話}\to\text{只抽事實、決定、待辦}；\;\text{內心吐槽、情緒字眼、對他人（長官／同事／客戶）的評語}\;\neg\text{進任何每日／週報 md／PDF（含 ⑤ 開發者段）}；\;\texttt{text}\;\text{閘擋常見吐槽字（mur mur、高大尚、做一堆沒用、被吊起來鞭…）；閘過仍須自檢語氣}$$

## Step 5: PDF・Deliver

```bash
/note-to-pdf {md} {images_dir} --template brief --out {pdf}
```

$$\text{Deliver}：\text{回報 pdf／md 路徑（repo 根相對）}；\;\text{要進版控}\to\texttt{git add -f}\;\text{（*.pdf／*.png 常被 .gitignore 排除）}\to\text{commit}\to\text{推該 repo 主線分支（prod 模式＝origin prod）}$$
$$\delta(\text{repo-weekly-report})=\text{Ctx}(\text{週區間＋落檔＋不覆蓋檔名})\to\text{Collect}(\text{本週})\to\text{Shots}(\text{真截圖·視窗}\le 3/\text{頁})\to\text{Md}(①..⑤；\text{FactOnly})\to\text{Gate}(\text{shots＋text})\to\text{note-to-pdf brief}\to\text{push}$$
