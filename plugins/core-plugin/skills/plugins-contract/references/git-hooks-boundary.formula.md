# Git Hooks Boundary（Formula-OS 不管理 git 層 hooks）

$$\text{GitHooksBoundaryLaw} = \text{Formula-OS 不管理}\;\{ \texttt{core.hooksPath}\;\text{設定值},\; \texttt{.git/hooks}\;\text{檔案本體},\; \texttt{hook.*}\;\text{設定式 key} \} \quad \text{（該層屬機器佈建範疇，非 Claude Code plugin/skill 範疇）}$$

$$\text{OwnershipLaw}: \begin{cases}
\text{某能力需要 git hook} & \to \text{優先}\;\text{repo 本地}\;\texttt{.git/hooks}（\text{per-repo，隨 clone 不共用}） \\
\text{機器級跨 repo 需求}（\text{如 gitleaks 全機 secret gate}） & \to \text{才用全域入口}（\texttt{core.hooksPath}\;\text{或 Git} \geq 2.54\;\text{的}\;\texttt{hook.<name>.command}）
\end{cases}$$

$$\text{CoexistenceLaw（依 Git 版本二擇一）} = \begin{cases}
\text{Git} < 2.54 & \to \text{傳統}\;\texttt{core.hooksPath}\;\text{檔案式入口，全機/全 repo 唯一，須\bf{鏈式轉呼叫}}（\text{全域 hook 腳本末尾偵測並 exec repo 本地同名 hook，不得覆蓋}） \\
\text{Git} \geq 2.54 & \to \text{優先原生設定式}\;\texttt{hook.<name>.event}/\texttt{hook.<name>.command}\;\text{多值 key}（\text{可跨全域/系統/repo 本地分層設定，同一事件原生支援掛多個 hook 依序執行，免手動 shim}）
\end{cases}$$

$$\text{現況}: \text{本機 Git 2.43} \to \text{現階段僅實作鏈式轉呼叫版本}（\texttt{\textasciitilde/.githooks/\{pre-commit,pre-push\}}\;\text{末尾} \texttt{exec}\;\text{repo 本地同名 hook，見} \texttt{device-setup}\;\text{GitHooksSetup} + \texttt{aicore\_symlink\_guard.py install\_hooks()}）；\text{Git} \geq 2.54\;\text{原生路徑待該版本成為下游主流後補實作}$$

$$\text{職責分工}: \begin{cases}
\text{device-setup} & \text{GitHooksSetup：只佈署 gitleaks pre-commit/pre-push 至}\;\texttt{\textasciitilde/.githooks}（\text{機器級，一次性，與 repo 無關}） \\
\text{formula-os-mount} & \text{repo 本地}\;\texttt{.git/hooks}\;\text{adapter shim（post-checkout/post-merge/post-rewrite），僅在該 repo 選擇「掛 global}\;\texttt{.ai-core}\text{」時觸發，呼叫既有}\;\texttt{aicore\_symlink\_guard.install\_hooks()} \\
\text{formula-os-deploy} & \text{不涉入 git 層 hooks 本體，僅在 Scan/Gate1 偵測到 mount 狀態與宣告不一致時提示改跑}\;\texttt{/formula-os-mount}
\end{cases}$$

---

$$\delta(\text{GitHooksBoundary}) = \text{Ownership}(\text{repo 本地優先，機器級才用全域}) \oplus \text{Coexistence}(\text{Git}{<}2.54\to\text{鏈式 shim；Git}{\geq}2.54\to\text{原生 hook.<name>.command 多值 key}) \oplus \text{現況}(\text{本機 2.43，僅鏈式}) \oplus \text{分工}(\text{device-setup=gitleaks 全域；formula-os-mount=repo adapter；formula-os-deploy=僅提示不介入})$$
