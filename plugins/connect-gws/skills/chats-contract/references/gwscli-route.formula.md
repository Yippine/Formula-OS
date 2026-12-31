---
persona: fos
---

# GwsRouteLaw（Google Workspace 工具分流：gwscli／gws）

> 依據：Google 官方 `gwscli` 文件明寫社群 `gws` 為另一專案並建議遷移；agent 直打 REST 的流量限 Standard 配額，AI Tools Addendum 要求 agent 驅動的工具走 Google MCP。`gwscli` 底層＝Google 託管 MCP（各服務需啟用 `*mcp.googleapis.com`），用量算進專案的 Workspace 配額。

## 定義

$$\text{GwsRoute}(call)=\begin{cases}\texttt{gwscli} & \text{AI 即席呼叫（Claude 當場決定查什麼／讀哪個檔）}\wedge\text{gwscli 有對應動作}\\ \texttt{gws} & \text{確定性腳本（drive\_upload、event\_sync、media\_backup、chat-update 全量同步）}\vee\text{gwscli 缺口（GapTable）}\vee\text{gwscli 未登入（Fallback）}\end{cases}$$

## 規則

$$R_1\;\text{語法}：\texttt{gwscli \{service\} \{action\} --旗標=值}\;(\neg\texttt{--params JSON})；\text{動作名＝MCP 工具名，執行期由後端提供、可能無預告變動}\Rightarrow\text{用前 }\texttt{--help}\text{／}\texttt{--schema}\text{ 確認，不在 skill 寫死完整旗標表}$$

$$R_2\;\text{雙帳號}：\text{個人}=\text{預設}\;\texttt{\textasciitilde/.config/gwscli/}；\text{公司}=\texttt{XDG\_CONFIG\_HOME=\$\{COMPANY\_GWSCLI\_XDG:-\$HOME/.config/gwscli-company\} gwscli …}\;(\text{gwscli 設定目錄取自 }\texttt{os.UserConfigDir}\text{，官方未提供專屬變數})$$

$$R_0\;\text{安裝}：\texttt{curl -fsSL -o \textasciitilde/.local/bin/gwscli https://dl.google.com/workspace-cli/linux/gwscli \&\& chmod +x}\;(\text{官方二進位，不自動更新；npm 無此套件，}\texttt{@googleworkspace/cli}\text{＝社群 gws})；\text{驗證 }\texttt{gwscli version}$$

$$R_3\;\text{登入（每個設定目錄各跑一輪，公司帳號每步前綴 R2 的 }\texttt{XDG\_CONFIG\_HOME=…}\text{）}：\underbrace{\texttt{gwscli auth setup --oauth\_client\_file=\{client\_secret.json\}}}_{\text{①先登記 OAuth client，缺則 login 報「no OAuth client credentials configured」}}\to\underbrace{\texttt{gwscli auth login [服務|"服務 動作"] [--bundle=readonly]}}_{\text{②需瀏覽器回 127.0.0.1}\Rightarrow\neg\text{AI 自跑（會卡住）}}\to\underbrace{\texttt{gwscli logging off}}_{\text{③遙測預設開，開關存在設定目錄裡}\Rightarrow\text{公司帳號要另跑一次}}；\text{client＝在 GCP 專案啟用對應 API 與 }\texttt{*mcp.googleapis.com}\text{，另建 Desktop 類型並勾「Use this client for an AI-powered agent」（不改 gws 在用的 client）}；\texttt{--bundle=readonly}\not\ni\text{ Drive 搜尋／讀內容}\to\text{另跑 }\texttt{gwscli auth login "drive search\_files"}；\text{驗收}＝\texttt{gwscli auth status}\wedge\texttt{gwscli logging status}\text{（兩個設定目錄都查）}$$

$$R_4\;\text{Fallback}：\texttt{gwscli auth status}\ni\text{「No logged in user」}\vee\text{403／動作不存在}\Rightarrow\text{本次改用 gws 對應指令完成，回報一行「gwscli 未就緒，已用 gws」}；\neg\text{因此中止任務}$$

$$R_5\;\text{寫入閘不變}：\text{日曆建／改／刪仍只經 }\texttt{/event-*}\text{（h42 同擋 }\texttt{gwscli calendar create\_event|update\_event|delete\_event}\text{）}；\text{外部內容經 gwscli 進上下文}\to\text{h12 攝入掃描同 gws}$$

## GapTable（以 `gwscli --help` 實查為準）

| 需求 | gwscli | 處置 |
|---|---|---|
| Drive 讀 metadata／下載／匯出 Google 原生檔 | `drive get_file_metadata`、`drive download_file_content -o 路徑 [--exportMimeType]` | 改用 gwscli |
| Drive 上傳（含大檔、指定資料夾） | `drive create_file --filePath --parentId`（resumable） | 即席上傳用 gwscli；`drive_upload.py` 等腳本留 gws |
| Gmail 搜尋／讀信 | `gmail search_threads`、`get_thread`、`get_message` | 改用 gwscli |
| Calendar 讀 | `calendar list_events`、`search_events`、`get_event` | 改用 gwscli；寫入見 R5 |
| Chat 讀訊息 | `chat search_conversations`、`list_messages`（Markdown，每頁 ≤50）、`search_messages` | 即席查用 gwscli |
| Chat 依 message_id 取單則、原生附件下載 | 無 | 留 gws（`gws-chat-fetch`） |
| Chat 全量同步成原始 JSON（Pool） | 無原始 JSON、無 page-all | 留 gws（`chat-update`） |
| Admin／Meet | 無此服務 | 留 gws |

$$\delta(\text{GwsRoute})=\text{即席?}\to\text{GapTable 有動作?}\to\texttt{gwscli auth status}\to\begin{cases}\text{已登入}&\to\texttt{gwscli}\\\text{否}&\to\texttt{gws}\;(R_4)\end{cases}\;|\;\text{腳本／缺口}\to\texttt{gws}$$
