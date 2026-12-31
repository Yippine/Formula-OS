# FosRoute：skill 異動落點三分流（261019）

> 消費方：`skill-update`／`skill-create`／`skill-archive` Step 0。判定機械化：`skill-update/scripts/fos_route.py {name} --json`（純讀）。

$$\text{dev} = \texttt{FOS\_SSOT\_ROOT} \wedge \texttt{PLUGIN\_PUBLISH\_ROOT}\;(\texttt{\textasciitilde/.ai-core/config/.env}，\text{皆為目錄})；\;\; owner(s) = \begin{cases}\text{dev} & \texttt{SSOT/.ai-core/plugins/*/PLUGIN.md}.includes \setminus excludes \\ \neg\text{dev} & \texttt{installed\_plugins.json}(\text{本 repo}\vee user).installPath/skills/s\end{cases}$$

$$\text{FosRoute}(s) = \begin{cases}
(a)\; owner \wedge \text{dev} & \to \text{Edit}(\texttt{SSOT/.claude/skills/s}) \to \text{Test} \to \text{Commit}_{SSOT} \to \text{Release} \to \text{Deploy} \\
(b)\; owner \wedge \neg\text{dev} & \to \neg\text{Edit}(\texttt{\textasciitilde/.claude/plugins/cache}) \to \text{Copy}(\text{cache} \to \texttt{\{repo\}/.claude/skills/s}) \vee \text{Download}(\to repo) \vee \text{回報 FOS 作者} \\
(c)\; \neg owner & \to \text{Edit}(\texttt{\{repo\}/.claude/skills/s})\;\text{照舊} \\
new & \to \text{skill-create}：\text{dev} \wedge \text{歸某包} \Rightarrow \text{建於 SSOT}+\text{PLUGIN.md includes} \to (a)；\text{否則建於 repo}
\end{cases}$$

> 不論從哪個 repo 以自然語言提出，(a) 都改 SSOT 原始檔，不改本 repo 的 plugin 安裝副本；(b) repo 內版本優先於 plugin 版（Claude Code 載入序），故複製到 repo 即生效且不汙染同機他 repo。

$$\text{BriefHygiene}: \text{派子代理寫 FOS skill／hook／測試}\Rightarrow prompt\ni\text{「不寫入使用者真名、主機名、雲端 ID、帳號、本機絕對路徑；範例與測試一律用假值」}；\;\because\text{ExitGate 到發布才擋，整包重來}；\;\text{執行者}=\text{派工方}$$

## 本 repo 外家改 FOS（發布前）

$$\text{ExtPR}(\Delta):\;\text{author}(\Delta)\ne\text{Claude}\wedge\Delta\cap\{\texttt{.claude/skills},\texttt{.claude/hooks}\}\ne\varnothing\Rightarrow\text{Open}\to\text{Review}_{Opus}(\text{完整 diff})\to\begin{cases}\text{Rebase}_{dev}\to\texttt{merge --ff-only}\to\text{Close}_{PR}\to\text{BranchReap} & \text{VERDICT: PASS}\\\text{退原外家續改（附理由）}\to\text{同一 PR 重測重審} & \text{否則}\end{cases}$$

$$\text{Open}=\begin{cases}\text{外家自行 commit＋開 PR} & \text{獨立窗}\\\text{沙盒只改檔、跑測試、回報}(\neg\text{commit／push／PR})\to\text{派工端驗 diff、代提交、代開} & \text{Claude 外派}\end{cases}；\;base=\begin{cases}\texttt{dev} & \text{遠端 dev 未落後}\\\texttt{pr-base/\{名\}}（\text{指到分支起點，關 PR 後刪}） & \text{落後；}\neg\text{為開 PR 推 dev}\end{cases}$$

$$\text{Review}_{Opus}=\texttt{h45\_merge\_gate.py test --base dev}\to\texttt{review-prompt \{分支\} --base dev}（\text{混合變更的提示可能只列高風險檔}\Rightarrow\text{補看完整 diff}）；\;\text{待審期間依 worktree-ledger 保留分支}；\;\text{rebase 改了補丁}\Rightarrow\text{重測重審}$$

$$\text{執}: \text{h45}(\text{受管操作查測試涵蓋；高風險路徑強制 Opus PASS})\oplus\text{自律}(\text{辨識外家、開 PR、全部送審、退修、關 PR})；\;\text{推送例外}=\text{僅上述施工分支與 pr-base，限有推送權的開 PR 方}（\text{沙盒禁令、任務明示禁令、dev／main 限制照舊}）$$

## (a) Release＋Deploy（開發機）

```bash
B=$FOS_SSOT_ROOT/.claude/skills/formula-os-release/scripts/fos_build.py
python3 $B --kc $FOS_SSOT_ROOT --fos $PLUGIN_PUBLISH_ROOT --slug {包} --expect {本輪 skill,...} --dry-run
python3 $B --kc $FOS_SSOT_ROOT --fos $PLUGIN_PUBLISH_ROOT --slug {包} --expect {本輪 skill,...} --publish [--accept-extra]
python3 $FOS_SSOT_ROOT/.claude/skills/formula-os-deploy/scripts/fos_deploy.py doctor --offline   # 唯讀：卡 release（R*）或卡 deploy（D*）
```

$$\text{Release} = \text{Test}(\text{skill 內 tests/}\;\text{pytest 全綠}) \to \text{Commit}_{SSOT}(\text{只本輪檔；除上述 PR 施工分支外，SSOT 的 dev 與 .ai-core 只由收尾的 `closeout_push.py` 推（git-commit CloseoutPushLaw）}) \to \texttt{--dry-run} \to \text{RoundScope} \to \texttt{--publish}(\text{ReleaseLock 內})$$

$$\text{RoundScope}: \forall\,item \in \text{變更清單}: [\text{本輪}\mid\text{非本輪}] \oplus \text{SSOT 自上次 tag 之 commit} \oplus \text{未提交}；\;\text{非本輪} \Rightarrow \text{回報必列}+\texttt{--accept-extra}；\;\text{未提交}\vee\text{疑半成品} \Rightarrow \textbf{STOP}\;\text{回報，不發}$$

$$\text{Deploy}（\text{PublishNoRushUpdateLaw，i71 對齊}）= \text{本機 Folder 來源就地載入：Release 即對新視窗生效，開著的視窗}\;\texttt{/reload-plugins}；\;\text{全域}\;\texttt{global}\;\text{延後批次（標「待全域更新」；AutoGlobalUpdate 由 pulse 每小時自動找安靜時機還清，不必再問使用者）}；\;\text{判讀／還清／回滾}\to\text{StrongRef}(\texttt{formula-os-deploy/references/release-deploy-sop.formula.md})$$

## FORBIDDEN

$$\neg\big[\text{Edit}(\texttt{\textasciitilde/.claude/plugins/cache/**})\;\text{（任何分流）}\;\vee\;(\neg\text{dev}\wedge\text{Publish}_{FOS})\;\vee\;(\texttt{--publish}\;\text{未經}\;\texttt{--dry-run})\;\vee\;\text{默默帶出非本輪變更}\;\vee\;\text{手動 push}(\text{SSOT／KC}\vee\texttt{\textasciitilde/.ai-core})（\text{例外＝上述 PR 施工分支、收尾的 closeout\_push.py}）\big]；\;\text{FOS 發布僅經}\;\texttt{fos\_build --publish}；\;\text{執行者}=\text{自律}$$
