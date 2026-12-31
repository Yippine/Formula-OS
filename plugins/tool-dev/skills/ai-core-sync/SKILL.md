---
name: ai-core-sync
description: "plugin install/update 後殘留補同步：outputStyle 啟用值＋未打包 scripts（CLAUDE.md 委派 claude-md-sync）；hooks/output-styles/trigger-map 已由 Formula-OS 六包承載。"
argument-hint: "[--legacy-hooks] [--no-gitignore] [--dry-run]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
destructive: true
blocked-by: []
blocks: []
references: [formula-os-deploy, statusline-sync, claude-md-sync, plugins-contract]
related: [formula-os-release, gitignore-sync, workflow-role-formula-os-ship]
scope: tool
---

# ai-core-sync
## 定義
$$\text{AICoreSync}_{v2} = \text{Preflight}(P_6) \to \text{ResidualScan} \to \text{Gate} \to \text{Execute} \to \text{Verify} \to \text{Report}$$

install 後的**殘留補同步**，非 KC→\~/.claude 全量部署器：六包 Formula-OS plugin 已承載 `hooks/`、`output-styles/`、`trigger-map.md`；本 skill 只管 scripts 未打包項、settings.json 的 `outputStyle` 啟用值；CLAUDE.md 委派 `claude-md-sync`（SSOT＝該 skill references，受管區塊＋三方比對）。

## 規則
$$R_1:\;\neg\text{複製}\;\{\texttt{hooks/},\texttt{output-styles/},\texttt{trigger-map.md}\}（\texttt{--legacy-hooks}\text{ 除外}）\wedge\neg\text{動}\;\texttt{permissions}\;\text{鍵}；\;\because\;\text{前三者 plugin 已承載}$$
$$R_2:\;\text{委派不重做}：\texttt{CLAUDE.md}\to\texttt{claude-md-sync}（\neg\text{自行複製}）,\;\text{statusline}\to\texttt{statusline-sync},\;\text{skills 分發}\to\texttt{formula-os-release}（T2：\text{skills}\to\texttt{legacy-skills-repo}\text{ 已移除、}\neg\text{保留}）$$
$$R_3:\;\neg\text{無 backup 覆寫 scripts}；\;\text{Preflight 失敗只回報＋建議，}\neg\text{代裝 plugin（不執行 install）}$$

## 架構
無腳本／hook；純流程 skill，呼叫 claude-md-sync、formula-os-deploy、statusline-sync、plugins-contract、formula-os-release。`permissions` 鍵不在寫入面（R₁）。

## 流程
## Preflight（PluginFirstLaw）
$$P_6 = \{core\text{-}foundation,\; core\text{-}agent,\; core\text{-}session,\; core\text{-}memory,\; core\text{-}task,\; core\text{-}repo\}$$

$$\forall p \in P_6: \texttt{claude plugin list --json} \ni p@formula\text{-}os \wedge enabled$$

$$\sim\text{Preflight} \to \text{ABORT} + \text{recommend}\;\texttt{formula-os-deploy \{repo\} --scope user}\quad\text{（不複製 hooks 兜底）}$$

## ResidualScan
$$\text{Residual} = \{scripts/\!\setminus\!\text{skill-owned},\; settings.outputStyle\} \;\cup\; \text{statusline-sync}(\text{delegate}) \;\cup\; \text{claude-md-sync}(\text{delegate})$$

$$\text{skill-owned}(s) \Leftrightarrow \exists\;\texttt{.claude/skills/*/scripts/}\{s\} \;\vee\; s \in \{\text{heartbeat.ps1},\;\text{heartbeat.xml}\}\;\text{（OS 排程載體，由 heartbeat-update 管）}$$

$$\Delta(c,\;dst) = \text{diff}(\texttt{\{KC\_ROOT\}},\; \texttt{\textasciitilde/.claude})$$

## Gate
```
📋 ai-core-sync Plan（residual only）
Preflight: {6/6 ✅ | ABORT 清單}

📁 scripts/（非 skill-owned）: {N} 異動
📄 CLAUDE.md:                  delegate → claude-md-sync plan
⚙️  settings.outputStyle:       {缺→寫 ai-core | 異→列出詢問 | 同→skip}
🖥️  statusline:                 delegate → statusline-sync

確認執行？ [y/N]
```

$$\text{Gate}: \sim\text{confirm} \to \text{abort}$$

## Execute
$$\text{Backup} = \text{mkdir}(\texttt{\textasciitilde/.claude/\_aicore-sync-backup-\{yyMMdd-HHmm\}/}) \to \text{cp}(\text{異動 scripts})$$

$$\text{RealCopy}(scripts\setminus\text{skill-owned}) \to \text{寫版本標記}\;\texttt{\textasciitilde/.claude/.aicore-sync.json} = \{kc\_commit,\; synced\_at,\; items\}$$

$$\text{OutputStyleLogic}: \begin{cases}
\text{settings.outputStyle 缺} & \to \text{寫}\;\texttt{"ai-core"} \\
\exists \wedge \neq \texttt{"ai-core"} & \to \text{列出現值} \to \text{Ask} \\
\exists \wedge = \texttt{"ai-core"} & \to \text{skip}
\end{cases}$$

$$\text{PreExecute}: \text{cp}(\texttt{settings.json},\;\texttt{settings.json.pre-\{tag\}.bak})$$

$$\text{statusline} \to \text{invoke}\;\texttt{statusline-sync}$$

$$\text{CLAUDE.md} \to \text{invoke}\;\texttt{claude-md-sync plan}\;\text{（受管區塊／三方比對／重複副本警告皆在該 skill）}$$

$$\texttt{--no-gitignore} \notin \text{args} \to \text{invoke}\;\texttt{gitignore-sync}(\texttt{\textasciitilde/.claude})$$

### --legacy-hooks（過渡開關，v3 移除）

$$\texttt{--legacy-hooks} \to \text{沿用 v1 GlobalHooksLaw + SettingsMergeLaw}: \text{RealCopy}(\{hooks,\;output\text{-}styles,\;statusline.sh,\;trigger\text{-}map.md\}) \to \text{MergeSettings}(hooks,\;statusLine\;\text{絕對路徑化}) \to \text{VerifyObligation}(\text{hook smoke test})$$

> 僅供 S8「KC 自吃六包 plugin」驗證完成前過渡使用；預設關閉；v1 完整語意見 `.claude/skills/ai-core-sync/SKILL.md` git 歷史（本檔 v1 tag 前版本）。S8 落地後整段移除。

## Verify

- Preflight 重跑 ✓
- `~/.claude/settings.json` 解析為合法 JSON ✓
- `outputStyle` 值符合預期 ✓
- backup 目錄存在 ✓
- `.aicore-sync.json` 版本標記已寫入 ✓
- `--legacy-hooks` 時：hooks smoke test（`echo '{}' | python3 dst/hooks/{hook}.py`，cwd=/tmp）exit ∈ {0} ∪ SafeNonZero

## Report

| 項目 | 動作 | backup 路徑 | 提示 |
|---|---|---|---|
| scripts/ | skip/copied | — | — |
| CLAUDE.md | delegated | — | via claude-md-sync |
| settings.outputStyle | skip/written/asked | — | 需 `/clear` 生效 |
| statusline | delegated | — | via statusline-sync |
| gitignore | delegated | — | via gitignore-sync（除非 `--no-gitignore`） |

$$\delta(\text{ai-core-sync}_{v2}) = \text{Preflight}(P_6\;\text{installed}\wedge\text{enabled} \to \sim \Rightarrow \text{ABORT}+\text{recommend formula-os-deploy}) \to \text{ResidualScan}(\{scripts\setminus\text{skill-owned},\; settings.outputStyle\} \cup \text{statusline-sync} \cup \text{claude-md-sync}) \to \text{Gate} \to \text{Execute}(\text{backup} \to \text{copy/write} \to \text{版本標記}) \to \text{Verify} \to \text{Report}；\;\texttt{--legacy-hooks}\;\text{過渡開關（S8 後移除）}$$
