---
title: MachineBranchLaw — Core Repo 各機分支律
source_skill: ai-core-contract
persona: fos
created: 2026-12-20
trigger: 在 Core Repo（~/.ai-core）commit／push／聚攏各機分支／跑 squash-release 前按需載入
note: 本檔為 SSOT；指向者＝git-commit AicoreCompanionLaw、squash-release MachineAlign、squash-release-all；機械＝aicore_commit.py（非 machine 分支警告）、release_all.py（machine 分支不列入壓縮）
---

# MachineBranchLaw

## 定義

$$D:\;\text{CoreRepo}=\texttt{\textasciitilde/.ai-core}\;(\text{使用者資料 repo})；\;\text{MachineBranch}(m)=\texttt{machine/\{m\}}，m=\text{機器短名（使用者取，非清單、不寫死）}；\;\text{Converge}=\text{各 }\texttt{machine/*}\text{ 收成同一條線}；\;\text{Release}=\text{併回 main}$$

$$\text{生命週期}:\;\text{各機各寫}\;\texttt{machine/\{m\}}\xrightarrow{\text{分岔}}\text{Converge}\xrightarrow{\text{使用者下 }\texttt{/squash-release}}\text{main}\xrightarrow{\text{MachineAlign}}\text{各機重接新 main}$$

## 規則

$$R_1\;\text{OwnBranch}:\;\text{本機在 CoreRepo 只 commit／push }\texttt{machine/\{本機\}}；\;\text{main}=\text{唯讀（aicore\_commit 拒）}；\;\text{不在 }\texttt{machine/*}\to\text{警告（不擋，舊機 dev 過渡）}；\;∵\text{各機不互蓋}$$

$$R_2\;\text{NewMachine}:\;\text{新機或仍在 }\texttt{dev}\text{ 的舊機}\to\texttt{git branch -m \{舊名\} machine/\{m\}}\to\text{首推 }\texttt{push -u origin machine/\{m\}}；\;\text{推前照 SecretHygiene 查機敏檔}$$

$$R_3\;\text{Converge}:\;\text{基準 }B=\text{tip 提交時間最新的 }\texttt{machine/*}；\;\forall o\neq B:\;\text{將 }o\text{ 在 }B\text{ 之外的 commit rebase 接到 }B\text{ 尾（LinearLaw：}\neg\text{merge commit）}；\;\text{只在 }B\text{ 那台做、只推 }B；\;\text{其他機自己 }\texttt{rebase origin/machine/\{B\}}\text{（同 patch 自動略過）後推自己那條}$$

$$R_4\;\text{ConflictTable}:\;\text{衝突檔}\in\begin{cases}\text{自動產生檔（index.json、graph／快取、打包產物）} & \to\text{任取一邊}\to\text{重產／重打包後再 add}\\ \text{追加型帳本（}\texttt{*.ndjson},\texttt{*.jsonl}\text{、逐行紀錄）} & \to\text{兩邊行聯集去重、保時間序（同 prod-mode CardMergeLaw 紀錄檔規則）}\\ \text{狀態檔（SESSION.md 前言、*.state.json、ledger 現況欄）} & \to\text{取基準 }B\text{ 版}\\ \text{其餘（筆記正文、設定、程式）} & \to\texttt{rebase --abort}\text{ 停下，列檔交使用者裁}\end{cases}$$

$$R_5\;\text{ReleaseUserOnly}:\;\text{CoreRepo 併 main}\Leftarrow\text{使用者親下 }\texttt{/squash-release machine/\{B\} --repo \textasciitilde/.ai-core}；\;\text{AI}\;\neg\text{主動併 main}\wedge\neg\text{主動跑 squash-release}；\;\texttt{squash-release-all}\text{ 對 }\texttt{machine/*}\text{ 恆不壓}；\;∵\text{main 歷史由使用者決定時機}$$

$$R_6\;\text{ConvergeBeforeRelease}:\;\exists\,o:\;\texttt{origin/machine/\{o\}}\not\subseteq B\;(\text{以 patch 計})\to\text{squash-release Preflight 列「未聚攏 }o\text{：}n\text{ 筆」}\to\text{先 R}_3\text{ 再壓}；\;∵\text{未聚攏的機器 commit 進不了 main}$$

$$R_7\;\text{MachineAlign}:\;\text{壓完 }tree(main)=tree(B)\to\begin{cases}\text{基準機} & \texttt{git update-ref refs/heads/machine/\{B\} main \{舊 tip\}}\;(\text{樹相等，工作區零接觸；SingleMode 先切回 }B\text{ 分支})\to\text{使用者推 main＋}\texttt{push --force-with-lease origin machine/\{B\}}\\ \text{其他機（下次開工）} & \texttt{fetch}\to A=\max\{c\in\texttt{machine/\{本機\}}\mid tree(c)=tree(\texttt{origin/main})\}\to\texttt{rebase --onto origin/main }A\to\texttt{push --force-with-lease}；\;A\text{ 找不到}\to\text{當作未聚攏，走 R}_3\text{（}B{=}\texttt{origin/main}\text{）}\end{cases}$$

## 架構

| 環節 | 執行者 | 機械／自律 |
|---|---|---|
| R1 本機分支檢查 | `.claude/hooks/aicore_commit.py`（git-commit AicoreCompanionLaw 呼叫） | 機械：main 拒、非 `machine/*` 回 `warn` |
| R3／R4 聚攏 | 基準機 AI 依使用者指示執行 | 自律（衝突按 R4，其餘停下） |
| R5 不自動壓 | `squash-release`（`disable-model-invocation`）、`release_all.py decide()` | 機械：`machine/*` 不列 eligible |
| R6／R7 | `squash-release` Preflight／MachineAlign | 自律（SKILL 流程步驟） |

$$\text{錨點一行}:\;A=\texttt{git log --format='\%H \%T' machine/\{本機\} | awk -v t=\$(git rev-parse origin/main\^\{tree\}) '\$2==t\{print \$1;exit\}'}$$

## 流程

$$\delta(\text{MachineBranchLaw})=\text{R}_1\text{ 各機寫自己分支}\to\text{R}_2\text{ 新機改名首推}\to\text{分岔}\to\text{R}_3\text{ 聚攏（R}_4\text{ 衝突表）}\to\text{R}_5\text{ 使用者下 squash-release}\to\text{R}_6\text{ 未聚攏先擋提醒}\to\text{R}_7\text{ 各機重接新 main}$$
