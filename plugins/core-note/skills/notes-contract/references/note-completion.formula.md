# Note Completion（混沌完備理論的 note 域實例）

> 通用定義、命名、揭露句 SSOT＝`ai-core-contract/references/chaos-completion-theory.formula.md`（本檔只放 note 域代換，不複製定義）。消費者：`note-complete`（層 0 分化＋補完，機械層 `note-complete/scripts/nc_ledger.py`）、`note-to-topics`（層 1 整合）、`notes-audit --check complete`（NG 評分）、`--check recommend`（NR 整合候選，定義權歸 note-to-topics）。

## 1. 代換表

| 通用槽 | note 域 |
|---|---|
| 單位 $T$ | 一份 note（`.ai-core/notes/{domain}/references/{stem}.md`，或 `-t/-p` 容器的 `references/`） |
| 主單元 | 主概念（可獨立成標題者） |
| $R_1$ 分化 | 拆檔：一篇多概念 raw → 每篇主概念＝1 的原子 note |
| $R_2$ 補完 | 補槽：對既有主張補定義／機制／例／反例（research 來源標明） |
| 候選問題清單 | `{out}/candidate-questions.md`（G2 冒出的新概念，交還使用者） |
| 層 1 整合 | `note-to-topics`：多篇 ≥ whole 的原子 → 主題＋教學序 |

## 2. 三層判準（單檔多節，一份 note 恆一個概念）

$$whole(n) \iff \text{主概念}(n)=1 \wedge \text{MECE（各節互斥、scope lock 內窮盡）} \wedge \forall c\in\text{主張}(n): \text{四槽齊}\vee\texttt{n/a} \wedge \text{outbound}(n)\ge 1$$

$$sharp(n) \iff whole(n) \wedge \exists\;\texttt{\#\# 精要}（\le 20\%\text{ 主張承載}\ge 80\%\text{ 解釋力；其餘列「已剪」；不新增內容）}$$

$$plain(n) \iff sharp(n) \wedge \exists\;\texttt{\#\# 白話}（\text{術語首現即一句解釋；產生器}=\text{reply-to-low 同級低階模型}）$$

$$\text{frontmatter}: \texttt{level: split|whole|sharp|plain}（\text{已達最高層}）\;+\;\texttt{complete\_hash}（\text{達標時內容 hash}）\;+\;\texttt{dirty: true}?（\text{再開放標記}）；\;\text{預設目標}=whole$$

## 3. 五道閘（note 域參數）

$$G_1: \text{拆後每檔主概念數嚴格遞減，}=1\text{ 停}\quad G_2: \text{補完只填槽，新概念}\to\texttt{candidate-questions.md}\quad G_3: \text{一輪無新概念無新連結}\to\text{停}$$

$$G_4: \text{每檔補完}\le 2\text{ 輪}\;\wedge\;\text{拆檔樹深}\le 3\;\wedge\;\text{每份原文}\le 30\text{ 檔}\;\wedge\;\text{research 預算固定}；\;\text{超限}\to\texttt{needs-human}$$

$$G_5: \texttt{\{out\}/.complete-ledger.jsonl}\ni\{source\_hash,\,note\_path,\,state,\,ts\}；\;hash\text{ 相同不重跑、state 低於目標才續做（中斷續跑）}$$

## 4. 流程律（note-complete 落地依據）

$$\text{Step 0 ImportGate}: \text{note-io-laws L5}（\text{原檔由 note-import 歸檔；不再自行 cp 原文}）；\;\text{無參數批次入口}=\texttt{notes/\_inbox/**}（\neg\texttt{--inbox}）$$

$$\text{PathLaw}: R_1^{*}\to R_2^{*}（\text{先拆後補}）；\;\text{每拆出一篇即寫檔（}\texttt{level: split}\text{）}，\;R_2\text{ 每輪原檔更新 level}；\;\text{context：每份原文一個 [sub]，寫完即釋放}$$

$$\text{Container}: \texttt{-t/-p/-n}（\text{note-io-laws L4，flag-registry 全域語意}）；\;\text{無旗標}\to\text{ContainerInfer 鏈}$$

$$\text{Reopen}: \text{新原文}\vee\text{candidate-question 有答}\vee\text{新 research} \to \texttt{dirty: true}\to\text{下次 note-complete 或 audit NG 撿回}$$

## 5. NG 評分（notes-audit `--check complete` 所用）

$$NG(n) = \begin{cases} 0 & \text{level}(n)\ge whole \wedge \neg dirty \wedge \text{hash}(n)=\texttt{complete\_hash} \\ 0.45\,\mathbb{1}[\text{主概念}(n)\ge 2] + 0.35\,\tfrac{\#\{c:\text{缺槽且未標 n/a}\}}{\max(|\text{主張}(n)|,1)} + 0.20\,\mathbb{1}[\text{outbound}(n)=0] & \text{否則} \end{cases}$$

$$\text{NG 動作建議（只輸出、不執行）}: \mathbb{1}[\text{主概念}\ge 2] \to \text{分化}；\;\text{缺槽} \to \text{補完}；\;\text{皆指向}\;\texttt{note-complete --from-audit \{report\}}$$
