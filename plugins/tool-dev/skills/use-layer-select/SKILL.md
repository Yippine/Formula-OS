---
name: use-layer-select
description: "UI／桌面自動化先過 L0-L3 四層選層，禁直上重工具。Trigger：瀏覽器自動化/桌面自動化/browser use/computer use/UIA/pixel/畫面點擊/遠端桌面操作。"
user-invocable: true
layer: 3
blocked-by: []
blocks: []
references: [conscience-contract]
related: [windows-mcp-setup, browser-verify, web-fetch-dynamic]
type: tool
context-cost: light
scope: tool
---
# use-layer-select（選層規範律 · browser/computer/os use）
## 定義
$$\boxed{\text{use-layer-select} = \text{任何 UI/桌面自動化需求先過此律} \to \text{決定用哪一層} \to \text{禁止未過層即上重工具}}$$

> **定位**：非工具本身，是決策裁決型 skill。凡涉及「操作瀏覽器/操作桌面/控制 App/擷取畫面」的需求，先在此裁決選層，再 dispatch 對應工具。
## 規則
### 五、安全律
$$L_2/L_3 = \text{external\_effect} \Rightarrow \text{conscience-contract 確認門}$$

$$\text{Windows-MCP} \begin{cases}
\text{預設} & \text{不啟用} \\
\text{啟用/停用} & \text{經 } \texttt{windows-mcp-setup}\;\text{skill} + \text{user Y} \\
\text{建議} & \text{per-session enable} \to \text{用完 disable}
\end{cases}$$
## 架構
無腳本／hook；純流程 skill，呼叫 conscience-contract
## 流程
## 一、四層模型（keystone）
$$\text{UseLayer} = \begin{cases}
L_0\;\text{API/CLI 層（最優先）} & \text{gh/curl/docker/frappe API/powershell.exe interop（檔案/排程/registry）——能不開 UI 就不開} \\
L_1\;\text{DOM 層} & \text{對象=網站} \to \text{browser-verify（Playwright）} \mid \text{chrome-devtools 直控宿主 Chrome} \\
L_2\;\text{a11y 層} & \text{原生桌面 App/Electron} \vee \text{DOM 定位失效} \to \text{Windows-MCP（UIA tree）} \\
L_3\;\text{pixel 層（最後手段）} & \text{canvas-heavy/RDP 畫面/純視覺} \to \text{Windows-MCP } \texttt{use\_vision=True}
\end{cases}$$

## 二、選層判準表
$$\text{token 成本}: L_0 < L_1 < L_2 < L_3 \qquad \text{速度}: L_0 > L_1 > L_2 > L_3 \qquad \text{脆弱度}: L_3 > L_2 > L_1 > L_0 \qquad \text{權限風險}: L_2/L_3 = \text{全桌面控制}$$

## 三、升層舉證律
$$\boxed{\text{升層}(L_i \to L_{i+1}) \Leftarrow \text{結構理由}(\text{DOM 無 selector} \vee \text{非瀏覽器對象} \vee \text{視覺關鍵})}，\quad \neg\text{理由} \Rightarrow \text{Gate Fail}$$

> 仿 task-run 之 OrchestrationLaw 精神：升層需結構理由，非圖方便。

## 四、例外律（skills ≻ MCP 原則之合法例外）
$$\boxed{L_2/L_3 \Rightarrow \text{結構性必須 MCP}}：\text{WSL2 邊界} \Rightarrow \text{桌面控制進程必在 Windows 端，}\nexists\;\text{純 skill 路線}$$

$$\Rightarrow \text{此為 AI Core「skills} \succ \text{MCP」原則的}\textbf{合法例外}\text{，非違反}$$

## 六、WSL2 邊界註記
$$\begin{cases}
\text{WSL 內程式} & \nrightarrow \text{控制宿主桌面/鏡頭} \\
\text{powershell.exe interop} & = L_0\;\text{的宿主橋} \\
\text{chrome-devtools} & \text{需宿主 Chrome 開 } \texttt{--remote-debugging-port}
\end{cases}$$

## 七、裁決流程
1. Frame 需求：對象是網站、原生 App、還是純畫面（RDP/canvas）？
2. 先試 $L_0$：是否有 CLI/API 可達成，完全繞過 UI？
3. 若對象=網站 → $L_1$（browser-verify 或 chrome-devtools）；若 DOM selector 失效或非瀏覽器對象 → 舉證升 $L_2$。
4. $L_2$ 仍無法定位（canvas-heavy/純視覺）→ 舉證升 $L_3$。
5. $L_2/L_3$ 前置：確認 Windows-MCP 已啟用（否則先呼 `windows-mcp-setup`）+ conscience-contract 確認門通過。
6. 執行完畢後，若為 per-session enable，建議 disable 收回權限面。

$$\delta(\text{use-layer-select}) = \text{Frame}(\text{對象}) \to L_0 \xrightarrow{\neg\text{可達}} L_1 \xrightarrow{\text{舉證}} L_2 \xrightarrow{\text{舉證}} L_3，\quad \forall i{\geq}2: \text{conscience-contract 確認門} \wedge \text{Windows-MCP session-scoped}$$

