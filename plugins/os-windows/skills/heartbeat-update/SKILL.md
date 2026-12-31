---
name: heartbeat-update
description: "變更/修復 OS 排程心跳全鏈（排程參數/XML重建/wrapper修復）：確認門+驗收律。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [ai-core-loop, heartbeat-read]
related: [heartbeat-read]
type: tool
context-cost: medium
destructive: true
disable-model-invocation: false
scope: domain
domain_tag: windows
---

# heartbeat-update
## 定義
$$\text{Goal} = \text{任何系統態變更（排程參數/XML/wrapper）先 diff 展示} \to \text{ConfirmGate} \to \text{執行} \to \textbf{強制驗收}(\text{非事後補述})$$
## 規則
$$R_1:\;\text{系統態變更先 diff 展示並 ConfirmGate，XML 為 UTF-16LE＋BOM，執行後強制驗收}；\;∵\;\text{未確認或編碼錯誤會使排程失效且難以察覺}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；承接 heartbeat-read 判定，操作 schtasks XML 與 wrapper。

> 先跑 `/heartbeat-read` 定位問題落於三層檢查序（存在/跑成功/寫對地方）哪一層，再依下列對應 Step 修復。
> 本 skill 只動排程層與 wrapper，不動 `.claude/hooks/heartbeat_gate.py` 判準邏輯本身（判準變更屬另一決策，非本 skill 範疇）。

## Step 1: 定位（複用 heartbeat-read 輸出）
$$\text{Locate} = \text{heartbeat-read 判定} \to \begin{cases}
\text{第一層（不存在/停用）} & \to \text{Step 2（重建/啟停排程）} \\
\text{第二層（wsl\_launch\_fail 反覆）} & \to \text{Step 3（修 wrapper 路徑律）} \\
\text{第三層（gate 事件缺席）} & \to \text{Step 3（wsl 側指令/路徑排查）} \\
\text{參數調整（間隔/錨點時刻）} & \to \text{Step 2}
\end{cases}$$

## Step 2: 排程參數變更 / XML 重建
$$\text{XML 重建律} = \text{schtasks XML 匯入 MUST 為真 UTF-16LE + BOM}\;\text{（既定踩坑律，勿用 UTF-8 另存）}$$

$$\text{HiddenWindowLaw} = \text{動作恆為 }\texttt{wscript.exe //B //Nologo "…\\run-hidden.vbs" powershell.exe …}\;\text{（不冒視窗、保留結束碼；SSOT＝schedule-contract HiddenWindowLaw，範本＝}\texttt{.claude/scripts/ai-core-heartbeat*.xml}\text{）}$$

$$\text{Ops} = \begin{cases}
\text{改間隔} & \to \texttt{schtasks /change /tn "AI-Core-Heartbeat" /ri \{分鐘\}} \\
\text{改錨點時刻} & \to \texttt{schtasks /change /tn "AI-Core-Heartbeat-Anchor" /st HH:mm} \\
\text{啟停} & \to \texttt{schtasks /change /tn \{name\} /enable|disable} \\
\text{結構性重建（新任務/觸發器組合變更）} & \to \text{生成 XML（UTF-16LE+BOM）} \to \texttt{schtasks /create /tn \{name\} /xml \{path\} /f}
\end{cases}$$

## Step 3: Wrapper 修復（`.claude/scripts/ai-core-heartbeat.ps1`）
$$\text{已知律（260707 修復基準，勿回退）} = \begin{cases}
\text{絕對路徑律} & wsl.exe = \texttt{\$env:windir\\System32\\wsl.exe} \\
\text{Sysnative 保護} & \neg\text{Test-Path System32} \to \text{Fallback Sysnative（32-bit host 重導向坑）} \\
\text{null fail-open} & \$LASTEXITCODE = null \to \text{視為「該跑」，記 gate\_null\_failopen，禁記為 skip}
\end{cases}$$

$$\text{修復原則} = \text{任何改動 MUST 保留上述三律}，\text{新增修復不得移除既有 fail-open/fail-silent 分支}$$

## Step 4: ConfirmGate（MUST，任何系統態變更前）
```
📝 heartbeat-update 變更預覽
目標: {schtasks 任務名 | ai-core-heartbeat.ps1}
變更前: {現況 diff 展示 / 現有排程參數}
變更後: {擬變更內容 diff / 新排程參數}
指令: {將執行的確切 schtasks / 檔案 Edit 內容}
→ 等待使用者 Y 才執行；使用者拒絕或未回應 = 中止，不落地任何變更
```

$$\text{ConfirmGate 律} = \forall\;\text{Step 2/3 變更} \Rightarrow \text{展示 diff} \to \text{AskUser} \to \{Y \to \text{執行} \mid N/\text{silent} \to \text{中止}\}$$

## Step 5: 執行
依 Step 4 確認內容執行 schtasks 指令或 Edit wrapper 檔案。

## Step 6: 強制驗收（MUST，非事後口頭補述）
$$\text{Acceptance} = \texttt{schtasks /run /tn \{name\}} \to \text{等待} \to \text{讀 } \texttt{.claude/state/heartbeat.log}\;\text{尾端}$$

$$\text{驗收判準} = \begin{cases}
\exists\;\text{新一筆 } wrapper\_start\;\text{（ts > 觸發時刻）} & \wedge \\
\exists\;\text{新一筆 } heartbeat\_gate\;\text{（同上）} & \Rightarrow \textbf{驗收通過（三層檢查序全通）} \\
\neg\exists\;wrapper\_start & \Rightarrow \textbf{驗收失敗}\;\text{（回 Step 3，wrapper/路徑仍有問題）} \\
\exists\;wrapper\_start\;\wedge\;\neg\exists\;gate & \Rightarrow \textbf{驗收失敗}\;\text{（wsl 側指令仍未達 python3，回 Step 3）}
\end{cases}$$

$$\text{報告} = \text{變更內容} + \text{驗收指令輸出} + \text{帳本新增行} + \{\text{通過} \mid \text{失敗（定位第幾層+建議）}\}$$

---

$$\delta(\text{heartbeat-update}) = \text{Locate（承接 heartbeat-read 判定）} \to \{Step2\;\text{排程參數/XML(UTF\text{-}16LE+BOM)} \mid Step3\;\text{wrapper(絕對路徑/Sysnative/null fail\text{-}open 三律不可退)}\} \to \text{ConfirmGate（MUST diff 先行）} \to \text{執行} \to \text{強制驗收（schtasks /run → 帳本新行判讀，非通過即回修）}$$
