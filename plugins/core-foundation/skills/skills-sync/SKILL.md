---
name: skills-sync
description: "Sync skills source→target：overwrite matching, copy source-only, preserve target-only."
argument-hint: "[target-skills-path] [source-skills-path] [--kc <kc-root>]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [skills-contract, skill-create]
related: []
type: tool
context-cost: heavy
disable-model-invocation: false
scope: core
---
# Skills Sync
## 定義
$$\text{SkillsSync} = \text{PathResolve} \to \text{DirDiff} \to \text{SyncPlan} \to \text{Gate} \to \text{Execute} \to \text{Report}$$
## 規則
$$R_1:\;\text{Execute}\ni\text{rm -rf}(dst/s)\Rightarrow\text{Gate}(\text{Preview}\to\text{approval})\prec\text{Execute}，\sim\text{approval}\to\text{abort}；\;∵\;\text{覆寫是破壞性操作}；\;\text{自律}$$
$$R_2:\;\text{DstOnly}\to\text{保留不動}，\text{SrcOnly}\to\text{只新增}；\;∵\;\text{target 專屬 skill 不在 source，同步不可刪}；\;\text{自律}$$
$$R_3:\;\text{KCRoot}=\text{args}\mid\text{env}\mid\textbf{ABORT}，\text{不臆測路徑}；\;∵\;\text{路徑錯會 rm -rf 非預期目錄}；\;\text{自律}$$
## 架構
無腳本／hook；純流程 skill，只用 shell（rm／cp）；references＝skills-contract、skill-create。
## 流程
### PathResolve
$$\text{KCRoot} = \text{args}[\texttt{--kc}] \mid \texttt{\$AI\_CORE\_SSOT\_DIR}\;（\texttt{.ai-core/config/.env}，\text{SSOT repo 根}）\mid \textbf{ABORT}（\text{不臆測路徑}）$$
$$\text{src} = \text{args}[1] \mid \text{KCRoot}\texttt{/.claude/skills}$$
$$\text{dst} = \text{args}[0] \mid \texttt{.claude/skills}(\text{cwd})$$
$$(\text{src} \nexists \lor \text{dst} \nexists) \to \text{Ask}$$
### DirDiff
$$\text{Overlap} = \text{Skills}(\text{src}) \cap \text{Skills}(\text{dst})$$
$$\text{SrcOnly} = \text{Skills}(\text{src}) \setminus \text{Skills}(\text{dst})$$
$$\text{DstOnly} = \text{Skills}(\text{dst}) \setminus \text{Skills}(\text{src}) \quad \text{（保留不動）}$$
### SyncPlan
```
🔄  覆寫技能 (src → dst)：{|Overlap|}  skills
➕  新增技能 (src-only)：  {|SrcOnly|}  skills
🔒  保留技能 (dst-only)：  {|DstOnly|}  skills
```
### Gate
$$\text{gate} = \text{Preview} \to \text{approval} \to \text{Execute} \mid \sim\text{approval} \to \text{abort}$$
顯示 SyncPlan 完整清單，**詢問確認後才執行**（覆寫技能為破壞性操作）。
### Execute
$$\forall s \in \text{Overlap}: \text{rm -rf}(dst/s) \to \text{cp -r}(src/s,\; dst/)$$
$$\forall s \in \text{SrcOnly}: \text{cp -r}(src/s,\; dst/)$$
### Report
```
✅ Skills sync complete
src: {src}
dst: {dst}

🔄 覆寫技能：{Overlap list}
➕ 新增技能：{SrcOnly list}
🔒 保留技能：{DstOnly list}
```

---
$$\delta(\text{skills-sync}) = \text{PathResolve}(\text{src}\|KC\_default,\;\text{dst}\|cwd) \to \text{DirDiff}(\text{Overlap}{\cap}\text{SrcOnly}{\cup}\text{DstOnly}) \to \text{Gate}(\text{preview}{\to}\text{approve}) \to \text{Execute}(\text{overwrite Overlap, copy SrcOnly, preserve DstOnly}) \to \text{Report}$$
