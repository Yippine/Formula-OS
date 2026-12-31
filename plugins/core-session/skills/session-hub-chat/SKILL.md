---
name: session-hub-chat
description: "中心討論端切聊天模式：對話直接回覆不走路徑式輸出，原話＋回覆逐輪寫進聊天卡；再跑 /session-hub-discuss 切回工作。"
compatibility: "Claude Code only"
argument-hint: "{[repo:]acs}"
user-invocable: true
layer: 5
extends: session-hub-discuss
blocked-by: [sessions-contract, session-hub-discuss]
blocks: []
references: [sessions-contract, session-hub-discuss]
related: [session-hub-discuss, session-mode]
type: tool
context-cost: low
scope: core
---

# Session Hub Chat
## 定義
$$\text{HubChatMode}(acs) = \texttt{discuss-enter \{acs\} --chat --apply} \to \begin{cases} chat.result=on & \to state\{chat{=}true,\,chat\_acs\} \\ \text{ChatNoCard} & \to \text{照一般討論端進場，對話一行說明未開聊天模式} \end{cases}$$
## 規則
$$R_1:\;\text{聊天模式}\Rightarrow\text{對話直接回覆，原話＋回覆逐字寫入聊天卡}\;\wedge\;\neg\{\text{派工},\text{寫工作卷軸},\text{session-send},\text{另寫 ai turn（h3 自動入聊天卡）}\}；\;∵\;\text{防工作輪汙染聊天卡}；\;\text{執行者：h3／h7}$$
## 架構
discuss-enter --chat；依賴 session-hub-discuss、sessions-contract；state.chat 由 h7 注入。
## 流程
開窗指令帶 `--shell-switch` 時，將旗標及值原樣轉交 `discuss-enter`。
$$\text{前提}：acs=\text{正式中心}\;\wedge\;\exists\,\text{active 聊天卡}\;（\texttt{hub-pref chat\_acs}\succ\text{SESSION.md }\texttt{chat: \{中心\}}，\text{判準 SSOT}=\texttt{sv\_config.hub\_chat\_card}）；\;\text{非正式中心（臨時中心、一般 ACS）禁開聊天模式}$$
$$\text{Turn}：\text{對話直接自然回覆}（\neg\text{turn 檔}，\neg\text{PathOnlyChatLaw}，\neg\text{響鈴}）；\;\text{可順手查檔回答}；\;h3\;\text{收工}\to\text{原話＋回覆逐字寫進聊天卡}\;\wedge\;\text{中心 user 半步標}\;ai\_skipped{=}chat\;（\neg\text{工作卷軸}）$$
$$\text{WorkAsk}：\text{本則為工作交辦}（\text{派工}\vee\text{回待裁}\vee\text{要改檔}）\to\text{簡短回應}\oplus\text{末行「要正式處理請 /session-hub-discuss 切回工作模式」}；\;\neg\text{派工}，\neg\text{寫工作卷軸／他卡}，\neg\text{session-send}$$
$$\text{Switch}：\texttt{/session-hub-discuss \{acs\}}\to\text{新 state 無 chat}=\text{工作模式}；\;\text{工作模式不再逐輪轉入聊天卡（禁把聊天輪轉進聊天卡；只有 }\texttt{/session-hub-chat}\text{ 進場才轉）}；\;h7\;\text{每輪依 }state.chat\text{ 注入聊天或工作提示}$$
$$\text{DirectStickyLaw 不適用}：\text{聊天模式恆對話直出}；\text{工作模式＝HubDirectOutLaw（session-hub-discuss R}_4\text{）：預設同樣直出，中心設 }direct\_out{=}false\text{ 才依 h7 ⟪直出⟫}$$
$$\delta(\text{session-hub-chat})=\texttt{discuss-enter --chat}\to state.chat \to \text{對話直出} \to h3\,\text{HubChatRoute}(\text{聊天卡}) \to \text{WorkAsk 提示切回}；\;\texttt{/session-hub-discuss}\Rightarrow chat{=}\emptyset$$