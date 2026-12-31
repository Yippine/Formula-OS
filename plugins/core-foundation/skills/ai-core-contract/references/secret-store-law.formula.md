---
title: SecretStore — 機敏值單一存放律
source_skill: ai-core-contract
created: 2026-11-30
trigger: 要存放、搬移、匯入金鑰／帳密／序號，或機敏值疑似入 git 歷史時按需載入；常駐層只留一行指路
note: 常駐層 SecretHygiene 段只留一行指路，本檔為全文；閘＝h14_secret_guard.py＋gitleaks
---

# SecretStore

$$\text{SecretStore}（\text{**單一存放律**：一值一處}）=\begin{cases}\text{AI Core config（}`personas/fos/secrets/`\text{ 的 }`.env`／`*.local*`\text{，cutover 前在 }`config/`\text{，路徑一律經 }`persona_paths.secret_env_path()`\text{；}`site_config.json`\text{），非機敏備註＝config 註解} & \text{程式／腳本／skills 會讀}\\ \text{本機密庫，檔名}⊨`~/.ai-core/.gitignore`\text{ SecretHygiene（}`* API Key.md`、`* Token.md`、`* Password.md`、`* Account.md`、`*recoverycode.md`\text{ 等）}∧`git check-ignore`\text{ 驗；未命中改檔名，不逐檔加規則} & \text{只留存（備用代碼、序號、帳密）}\end{cases}；\text{搬檔}=\text{shell}∧\text{值}∉\{\text{對話},\text{turn},\text{Gate}\}；\text{匯入}=`note-import`\text{ Step 1.5 SecretBranch}；\text{入 git 歷史}∧\text{曾 push}⇒\text{視同外洩}:\text{**先輪換**}→`git filter-repo --replace-text`→\text{force push}→\text{通知所有 clone 重抓}$$

$$\delta(\text{SecretStore})=\text{分類（程式會讀}\mid\text{只留存）}\to\text{選唯一存放處}\to\texttt{git check-ignore}\text{ 驗}\to\text{值}\notin\{\text{對話},\text{turn}\}；\;\text{曾 push}\Rightarrow\text{先輪換}$$
