---
name: device-setup
description: "新設備初始化：自動配置 git、git-wip、bashrc、字型、Cursor 設定與擴充套件。"
argument-hint: [wsl|ubuntu]
user-invocable: true
layer: 5
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: []
resources: []
scope: tool
---
# device-setup
## 定義
$$\text{DeviceSetup} = \texttt{bash scripts/setup.sh}$$

$$\text{Pipeline}: \text{EnvDetect} \to \text{PreCheck} \to \text{FontSetup} \to \text{GitSetup} \to \text{GitWipSetup} \to \text{GitHooksSetup} \to \text{BashrcSetup} \to \text{CursorSetup} \to \text{ExtSetup} \to \text{Report}$$
## 規則
$$R_1:\;\text{VersionCheck 冪等：symlink 跳過、同 hash 跳過、異 hash 先備份再裝；∵ 重跑不得破壞既有設定；執行者＝scripts/setup.sh}$$
$$R_2:\;\text{core.hooksPath 已指別處只警告不覆蓋，gitleaks 缺失只警告不強裝；∵ 尊重使用者既有全域選擇；執行者＝scripts/setup.sh}$$
$$R_3:\;\text{credential 區塊只在 gh 已登入時寫入；∵ 否則寫出無效 helper；執行者＝setup.sh PreCheck}$$
## 架構
`scripts/setup.sh` ⊇ font-install-{win.ps1|linux.sh}、git-wip、githooks-{pre-commit|pre-push|commit-msg}、bashrc-custom.sh、cursor-{settings|keybindings}.json；`resources/JetBrainsMono.zip`。
## 流程
## 通用原語
$$\text{VersionCheck}(src,\; dst) = \begin{cases}
\text{symlink}(src) & \to \text{warn} + \text{skip} \\
\neg\exists\; dst & \to \text{Install}(src \to dst) \\
H(src) = H(dst) & \to \text{skip（unchanged）} \\
H(src) \neq H(dst) & \to \text{Backup}(dst) \to \text{Install}(src \to dst)
\end{cases}$$

$$H(f) = \texttt{sha256sum}(f),\quad \text{Backup}(f) = f\texttt{.bak.YYYYMMDD\_HHMMSS}$$

$$\text{BashrcHash}: H_{dst} = \texttt{sha256sum}(\text{mktemp}(\text{sed 提取 marker 區塊})) \quad (\text{格式與 }H_{src}\text{ 一致，消除 printf 截斷 bug})$$

## EnvDetect
$$\text{Env} = \begin{cases} wsl & \texttt{/proc/version} \ni \text{"microsoft"} \\ ubuntu & \text{otherwise} \end{cases} \qquad \text{CursorRoot} = \begin{cases} \texttt{/mnt/c/.../Cursor/User} & wsl \\ \texttt{\textasciitilde/.config/Cursor/User} & ubuntu \end{cases}$$

## PreCheck
$$\text{ghOK} = \exists\;\texttt{gh} \wedge (\texttt{gh auth status} = 0)$$

$$\text{CredentialDecision} = \begin{cases} \text{ghOK} & \to \text{GitSetup 含 credential 區塊} \\ \neg\text{ghOK} & \to \text{skip credential} + \text{warn} \end{cases}$$

## FontSetup → `scripts/font-install-{win.ps1|linux.sh}`
$$\text{FontSetup} = \neg\text{FontInstalled} \to \text{Install}(\text{Env})$$

$$\text{Install}(wsl) = \exists\;\text{resources/JetBrainsMono.zip} \to \texttt{font-install-win.ps1} \mid \texttt{winget.exe install JetBrains.JetBrainsMono}$$

$$\text{Install}(ubuntu) = \texttt{font-install-linux.sh} \quad (\text{local zip} \succ \texttt{apt})$$

## GitSetup
$$\text{AliasPolicy}: \forall (k,v) \in \text{Aliases} \to \texttt{git config --global alias.}k\;v \quad (\text{idempotent，key-level drift 自動修正})$$

$$\text{Add}: +\texttt{git config --global alias.NEW VALUE} \quad \text{Remove}: +\texttt{git config --global --unset alias.OLD}$$

$$\text{CredentialWrite}(\text{ghOK}) = \texttt{git config --global credential.\{url\}.helper} \times 2$$

## GitWipSetup → `scripts/git-wip`（canonical source）
$$\text{GitWipSetup} = \text{VersionCheck}(\texttt{scripts/git-wip},\; \texttt{\textasciitilde/.local/bin/git-wip}) \to \texttt{chmod +x}$$

## GitHooksSetup → `scripts/githooks-{pre-commit|pre-push|commit-msg}`（260924，gitleaks 全域 secret gate；261018 commit-msg＝title 禁中文／全形閘；canonical source）
$$\text{GitHooksSetup} = \forall h \in \{\text{pre-commit},\text{pre-push},\text{commit-msg}\}: \text{VersionCheck}(\texttt{scripts/githooks-}h,\; \texttt{\textasciitilde/.githooks/}h) \to \texttt{chmod +x} \to \text{HooksPathSet}$$

$$\text{HooksPathSet} = \begin{cases} \nexists\;\texttt{core.hooksPath} & \to \texttt{git config --global core.hooksPath \textasciitilde/.githooks} \\ = \texttt{\textasciitilde/.githooks} & \to \text{skip（已設）} \\ \neq \texttt{\textasciitilde/.githooks} & \to \text{warn，不覆蓋（尊重使用者既有全域選擇）} \end{cases}$$

$$\text{只佈署 gitleaks pre-commit/pre-push；三個 adapter（post-checkout/post-merge/post-rewrite）不歸此步驟，屬 repo 掛 global 語意，見 } \texttt{formula-os-mount}\text{（呼叫既有 } \texttt{aicore\_symlink\_guard.install\_hooks()}\text{）}$$

$$\text{gitleaks 二進位缺失} \to \text{只警告，不擋 commit，不強制安裝（沿用現機 hook 腳本內建行為）}$$

## BashrcSetup → `scripts/bashrc-custom.sh`（marker-bounded block）
$$\text{BashrcSetup} = \text{MarkerCheck}(\texttt{\textasciitilde/.bashrc}) \to \begin{cases} \neg\text{marker} & \to \text{Append} \\ \text{marker} & \to \text{VersionCheck}(\text{canonical},\;\text{extracted}) \end{cases} \to \texttt{source \textasciitilde/.bashrc}$$

- 多人憑證（只有多人共用的機器才裝，單人機跳過）→ /account-route-setup --multi（claude／gh／agy／gws 依目錄選帳號；另裝 `# >>> account-route:* >>>` 區塊，本 skill 不再收錄，兩處不重複維護）
- PATH 前置改成「已在就不再加」，免得 device-setup 區塊被移到檔尾後蓋過 `~/.local/acct-bin`。
- git 憑證 helper：`~/.local/bin/gh` 是 account-gh-setup 的 wrapper 時寫 `!$HOME/.local/bin/gh auth git-credential`，否則 `/usr/bin/gh`。

---

## CursorSetup → `scripts/cursor-{settings|keybindings}.json`
$$\text{CursorSetup} = \text{VersionCheck}(\texttt{scripts/cursor-settings.json},\;\$CursorRoot) + \text{VersionCheck}(\texttt{scripts/cursor-keybindings.json},\;\$CursorRoot)$$

## ExtSetup
$$\text{Target} = \{\texttt{esbenp.prettier-vscode},\;\texttt{catppuccin.catppuccin-vsc},\;\texttt{eamodio.gitlens},\;\texttt{shd101wyy.markdown-preview-enhanced},\;\texttt{subframe7536.custom-ui-style}\}$$

$$\text{ExtSetup} = \text{Missing} = \text{Target} \setminus \texttt{cursor --list-extensions} \to \forall e \in \text{Missing}:\texttt{cursor --install-extension}\;e$$

## Report
```
✅ device-setup complete
Env / Font / Git / git-wip / bashrc / Cursor / Extensions — per-step status
→ restart Cursor to activate
```

$$\delta(\text{device-setup}) = \texttt{scripts/setup.sh} \supseteq \{\text{EnvDetect},\;\text{PreCheck}(\text{ghOK}),\;\text{FontSetup},\;\text{GitSetup}(\text{idempotent}),\;\text{GitWipSetup}(\text{VersionCheck}),\;\text{GitHooksSetup}(\text{VersionCheck}\;\text{gitleaks pre-commit/pre-push＋commit-msg title gate} + \text{core.hooksPath 設定不覆蓋既有},\;\text{只警告不強制裝 gitleaks}),\;\text{BashrcSetup}(\text{marker}+\text{source}),\;\text{CursorSetup}(\text{VersionCheck}),\;\text{ExtSetup}(\text{diff})\}$$
