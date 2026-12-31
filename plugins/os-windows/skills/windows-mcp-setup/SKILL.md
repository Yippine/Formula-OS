---
name: windows-mcp-setup
description: "CursorTouch/Windows-MCP 生命週期管理：install/enable/verify/disable。預設不啟用，全桌面控制權需 user 確認。"
argument-hint: "[--install | --enable | --verify | --disable]"
layer: 3
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [use-layer-select]
related: [frappe-mcp-setup, use-layer-select]
scope: domain
domain_tag: windows
---
# Windows MCP Setup
## 定義
$$\text{定位}: \text{Windows-MCP}(\text{CursorTouch}) = \text{use-layer-select 選層律 L2/L3 之接線件};\quad \text{PreEnabled}=\text{False}$$

$$\text{Rationale}: \text{skills} \succ \text{MCP（合法例外情境）} \;\wedge\; \text{全桌面控制權}(\text{視窗切換}/\text{點擊}/\text{鍵盤輸入}) \Rightarrow \text{高風險} \Rightarrow \text{Default}=\text{disabled}$$

$$\text{Flag}: \begin{cases} \texttt{--install} & \to \text{Steps 1–2（首次，User-only Gate）} \\ \texttt{--enable} & \to \text{Steps 1, 3–5（每次會話啟用）} \\ \texttt{--verify} & \to \text{Step 5} \\ \texttt{--disable} & \to \text{Step 6} \\ \sim\text{flag} & \to \text{詢問使用者選擇} \end{cases}$$

---
## 規則
### 安全律
$$\text{Security}: \forall\;\text{實際桌面操作}(\text{點擊}/\text{輸入}/\text{視窗切換}) \to \text{conscience-contract 確認門} \xleftarrow{halt} C \vee U$$

$$C = \text{操作涉及不可逆狀態}(\text{檔案刪除}/\text{送出}/\text{付款});\quad U = \text{意圖不明確}$$

$$\text{禁止}: \text{背景長駐 enable}\;\wedge\;\text{未經確認之連續操作序列}(\text{每步仍須可中斷})$$

---

$$\delta(\text{windows-mcp-setup}) = \text{Probe}(uv) \to \begin{cases} \sim installed & \to \text{Install}(\text{User Gate}) \to \text{Smoke} \\ installed & \to \text{Smoke} \end{cases} \to \text{Enable}(\text{User Gate}) \to \text{Verify} \to \text{Task}(\text{conscience-gated}) \to \text{Disable}$$
## 架構
無腳本／hook；純流程 skill，呼叫 use-layer-select
## Step 1：Probe（唯讀，無需 Gate）
$$\text{Probe} = \text{PowerShellInterop}(\texttt{powershell.exe -Command "..."}) \oplus \text{UvCheck}(\texttt{Get-Command uvx.exe})$$

```bash
powershell.exe -Command "Get-Command uvx.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source"
```

$$\text{結果} \Rightarrow \begin{cases} \text{路徑輸出} & \to uv\;\text{已裝，跳 Step 2} \\ \text{空輸出} & \to \text{需 Step 2} \end{cases}$$

---

## Step 2：Install（User-only Gate，未裝才走）
$$\text{Install}(uv) \xleftarrow{\text{MUST}} \text{User 明確確認};\quad \text{禁止 AI 主動代執行 winget}$$

指引使用者於 Windows 端（非 WSL2 shell）擇一執行：

```powershell
# 方式 A：winget
powershell.exe -Command "winget install --id=astral-sh.uv -e"

# 方式 B：官方安裝腳本
powershell.exe -Command "irm https://astral.sh/uv/install.ps1 | iex"
```

> 安裝後需重新開啟 shell（PATH 刷新），或在 WSL2 側重新 `powershell.exe -Command "Get-Command uvx.exe"` 驗證。

---

## Step 3：Smoke Test
```bash
timeout 60 powershell.exe -Command "uvx.exe windows-mcp --help"
```

$$\text{失敗} \Rightarrow \text{回報錯誤訊息並 halt，不重試}\quad(\text{可能 = 首次 uvx 下載套件耗時，非致命})$$

---

## Step 4：Enable（User-only Gate，每次會話）
$$\text{Enable} \xleftarrow{\text{MUST}} \text{User 明確確認（本次會話需要桌面控制能力）}$$

```bash
claude mcp add windows-mcp --scope user -- powershell.exe -Command "uvx.exe windows-mcp serve"
```

$$\text{坑}: \text{若 } uvx.exe \notin PATH（\text{新裝未刷新}） \Rightarrow \text{改用完整路徑}\;\texttt{C:\\Users\\\{user\}\\.local\\bin\\uvx.exe}$$

> 引號巢狀坑：`--` 之後為子行程指令，`powershell.exe -Command "..."` 的雙引號須完整包住整段命令，不可拆開。

---

## Step 5：Verify
```bash
claude mcp list
```

$$\text{Pass} \Leftrightarrow \texttt{windows-mcp} \in \text{清單} \wedge \text{狀態} = \text{Connected}$$

$$\text{Pending approval} \Rightarrow \text{需開新 } \texttt{claude} \text{ session 手動核准}$$

---

## Step 6：Disable（用完即關）
$$\text{PerSessionLaw}: \text{Enable} \to \text{Task} \to \text{Disable}\quad(\text{不長駐，降低全桌面控制權曝險窗口})$$

```bash
claude mcp remove windows-mcp
```

---

