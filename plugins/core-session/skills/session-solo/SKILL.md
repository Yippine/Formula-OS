---
name: session-solo
description: "solo 端進場：一窗包辦不接力；ExclusiveGate 後登記 solo_ccs、開 mode，直寫白話 turn 進卷軸，對話只列路徑。"
compatibility: "Runs on Claude Code, Codex and agy; where the FOS hooks are not installed, run scroll sync by hand after each turn"
argument-hint: "{[repo:]acs} [指派備註…] [--force] [--prod]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, session-mode, session-reply, session-scroll-update, task-run]
related: [session-develop, session-discuss, session-next]
type: tool
context-cost: medium
scope: core
---

# Session Solo
## 定義
> SSOT＝`sessions-contract` §二十六 SoloLaw／ScrollLaw；設計＝`.ai-core/tasks/260101-demo-8ecad9/references/r22-scroll-solo-golden-standard.formula.md` §3、§6。solo＝一窗包辦、不接力，對照 develop／discuss 的接力。

$$\text{SessionSolo}(acs,\,note?) = \text{CCID} \to \text{Enter}(\text{ExclusiveGate}) \to \text{Consume} \to \text{Execute} \to \text{T2} \to \text{Scroll} \to \text{T4}$$

`S=${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py`
## 規則
$$R_1:\;\text{CCID 為空}\Rightarrow\text{ABORT；ACS 同時只有一種擁有方式}；\;∵\;\text{防誤綁他窗與雙方凍結}；\;\text{執行者：自律＋sessions-contract}$$

席位欄位 `develop_ccs`／`discuss_ccs`／`solo_ccs` 只經 ExclusiveGate 改，不直接手改。
## 架構
連線：sessions-contract、session-mode、session-reply、session-scroll-update、task-run。

## Step 1–2: CCID · Enter

$$\text{CCID}: self=\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;（\text{Codex、agy 窗由 }\texttt{host\_seat.py}\text{ 自動取本窗編號，免手填 --ccs}）；\;\emptyset\to\textbf{ABORT}（\text{防誤綁他窗}）；\;args[1{:}]=note\;（\text{指派備註原樣保留}）$$
$$\texttt{python3 "\$S" solo-enter \{[repo:]acs\} --apply [--force] [--prod] [--budget off|N|clear]} \to \text{JSON}\{result,\,exclusive,\,claimed,\,dir{=}\texttt{turns/solo},\,mode,\,unread[],\,consume,\,pack\}$$
$$\text{result} = \begin{cases}
ok & \to \text{續行；}exclusive.cleared\;\text{非空＝已清掉對方登記（離線者不問）} \\
ExclusiveGate & \to \text{問使用者一次（照 }ask\text{ 原句）}\to y \to \text{同指令加}\;\texttt{--force}；\;\neg y\to\text{不進場} \\
StateGuard & \to \text{本窗 mode 綁他 ACS 仍有效：回報並待確認後}\;\texttt{--force} \\
CwdGuard & \to \text{不執行，turn 寫「請在 \{expect\} 重開本端」；使用者明定就在此開}\to\texttt{--here} \\
ProdBranchGuard & \to \text{照 note 回報}
\end{cases}$$

$$\text{ExclusiveGate（§6 328）}: \text{ACS 同時只有一種擁有方式（接力 develop／discuss｜solo），}\neg\text{雙方凍結}；\;\text{對方在線}\wedge\neg\texttt{--force}\to\text{問一次}；\;y\vee\texttt{--force}\to\text{登記本窗}（solo\_ccs\leftarrow self,\;claude\_session\_ids\mathrel{+}=self）\wedge\text{清對方登記}（develop\_ccs\leftarrow null,\;discuss\_ccs\leftarrow[\,]）；\;\text{被關的一方做完當前這一輪才停（h7 下一輪偵測易主自動關 mode，}\neg\text{中途砍）}；\;\text{反向（develop／discuss 進場遇 solo 在線）同理}；\;\text{正常用法＝等跑完再換端}$$

## Step 3: Consume

$$pack.exists\to\text{先 Read 交接包}；\;unread\neq\emptyset\to\text{逐檔 Read（他 ACS 寄來的 writer，solo 是本 ACS 唯一消費者）}；\;\text{consume-mark 已由 solo-enter 執行}$$

## Step 4: Execute

$$\text{SoloInternal（§6 326）}: \text{內部 task-run／workflow／agent log 照用 formula／DSL（DetachFirstLaw、ModelFitLaw 同 session-develop Step 6）}；\;\text{只有回給使用者的 turn 直寫白話}$$

## Step 5: T2（直寫白話 turn）

$$\text{為何不寫 formula＋自轉 plain}: \text{formula 的用處}=\text{高階模型少寫字、交給便宜模型翻譯}；\;\text{單窗單模型省不到，雙寫反倍增輸出}\Rightarrow\text{直寫 T2，}\textbf{禁}\;\text{回給使用者的 turn 寫 formula 再自己轉 plain}$$
$$\texttt{python3 "\$S" turn-write \{acs\} --role solo --kind ai --solo-close --from-file \{草稿\} --apply}\;（\text{落 turns/solo/，與 h7 寫的 user 半步同號配對；進度行自動注入置頂＝大標之前；不登 INBOX）}；\;\text{骨架}=\texttt{plain-template}\text{（「## 一句話」＋「## Q\{i\}｜主題」；要你決定／要你做 節照列）}$$

## Step 6: Scroll

$$\text{h3 Stop 自動}\;\texttt{scroll sync}：\text{本輪 solo turn（及報告 plain）接到 ACS 根 SCROLL.md 尾端（零模型成本）}；\;\text{要即時}\vee\text{沒裝 hook（Codex、agy 常見）}\to\texttt{python3 "\$S" scroll sync \{acs\} --apply}；\;\text{使用者在 SCROLL.md 上回覆}\to\texttt{/session-reply}（role{=}solo\text{，回覆寫 turns/solo/ 後本窗直接執行）}$$

## Step 7: T4（PathOnlyChatLaw）

依 `chat-template` 的 solo 版列標頭與指標。待裁、提示、錯誤寫入 turn。直接在對話回覆且未落檔時，由 h3 依 ChatRecordLaw 補寫。

## 邊界

$$\text{座位邊界}\to\text{SeatLaw 的 NoSoloVariant（}`sessions-contract/references/seat-law.formula.md`\text{）}$$
$$\text{退場}: \texttt{/session-mode off}\to\text{刪 state＋讓出}\;solo\_ccs；\;\text{ctx 超門檻}\to\text{h3 不擋，T2 一句話提示換窗}；\;\text{commit 依使用者要求或}\;\texttt{/git-commit}$$

$$\delta(\text{session-solo}) = \text{CCID}(\emptyset\Rightarrow\textbf{ABORT}) \to \texttt{solo-enter}(\text{ExclusiveGate：在線}\wedge\neg force\to\text{問一次}\mid force\to\text{清對方登記，對方做完當輪才停}) \to \text{Claim}(solo\_ccs) \to \text{ModeOn}(role{=}solo,\,persistent) \to \text{Consume} \to \text{Execute}(\text{內部 formula／DSL}) \to \text{T2}(\texttt{turns/solo/}，\text{直寫白話}) \to \text{Scroll}(\text{h3 sync}) \to \text{T4}(\texttt{chat-template})$$
