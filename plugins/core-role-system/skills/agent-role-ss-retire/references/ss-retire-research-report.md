---
item-id: I4
theme: retire
role: ss-research
sphere: system
grid: [["退役","品質"],["退役","安全"],["退役","紀錄"],["退役","治理"]]
status: draft
---

# I4_r02 ss-research：退役（P-role・營運期終格）

$$\sigma(\text{退役}, C_4) = \text{sunset-plan} \to \text{data-preserve} \to \text{decommission}\quad(\text{⚠️ 已知 Type2 薄格，四公理源僅 ISO 12207 顯式命名})$$

---

## 1. SkeletonConfirm（骨架/lens 確認）

$$\text{骨架} = \underbrace{\text{sunset-plan}}_{\text{何時/何人/何影響}} \to \underbrace{\text{data-preserve}}_{\text{紀錄 lens 具身}} \to \underbrace{\text{decommission}}_{\text{基礎設施/資源終止}}$$

$$\text{偏序位置}: P_{10} \text{ 終點}（\uparrow\text{前置}=\text{演進}, \downarrow\text{回饋}=\text{知識回流組織（Knowledge Management）}）$$

$$\text{公理源錨點}: \text{ISO 12207 §2.4 Disposal}（\text{唯一顯式命名}） \mid \text{SWEBOK v4}=\varnothing \mid \text{DORA}=\varnothing \mid \text{SRE}=\varnothing \mid \text{ECC}=\varnothing（\text{§II 弱區未列})$$

$$\text{最危險混淆元素} = \text{演進}(migrate)：\text{演進} \to \text{migrate 到新系統} \neq \text{退役} \to \text{終止舊系統本身}（\text{見 §5 邊界律}）$$

## 2. WebSearch（4組 Query，摘要）

$$Q_1: \text{「ISO 12207 Disposal process / system decommissioning standard」}$$
$$Q_2: \text{「data retention archival migration-at-sunset legacy system retirement playbook」}$$
$$Q_3: \text{「退役自動化：infra teardown / cost cleanup tooling」}$$
$$Q_4: \text{「decommission vs migration boundary」}$$

$$\text{Finding}_1: \text{ISO 12207 Disposal} = \text{一句話目的（"終止系統存在，妥善退役"），無子流程分解，業界罕見以此為操作規範} — \boxed{\text{薄格確證}}$$

$$\text{Finding}_2: \text{資料保存側存在強規範} — \text{NIST SP 800-88（Media Sanitization：Clear/Purge/Destroy 三級）}、\text{GDPR/SOX 等法遵驅動的 retention schedule}、\text{雲端供應商 "data export before account closure" 慣例}$$

$$\text{Finding}_3: \text{退役自動化以「反向 IaC」形式存在（非獨立方法論）} — \texttt{terraform destroy} / \texttt{cloud custodian}（AWS 資源孤兒清除）/ FinOps 成本歸零稽核清單，皆是 IaC/監控工具的逆操作，非退役專屬框架$$

$$\text{Finding}_4: \text{企業顧問界存在「Legacy System Retirement Playbook」類非標準化方法論}（\text{如 Gartner/Forrester 顧問報告中的 7 步驟式模板：inventory→dependency-map→stakeholder-sign-off→data-archive→cutover→decommission→post-retire-audit}），\text{但無單一業界共識框架，各家步驟數/命名不一}$$

## 3. Top₂₋₃ 實務框架清單

$$m_1 = \text{ISO 12207 Disposal（標準層薄骨架）}: \{\text{起源}=\text{IEEE/ISO 官方標準}, L_3\text{標準化（但無操作細節）}, \text{代表工具}=\varnothing, \text{組合可能}=\text{提供合規性錨點，不足以單獨支撐 CFDS}\}$$

$$m_2 = \text{NIST SP 800-88 Media Sanitization（資料保存/銷毀子域框架）}: \{\text{起源}=\text{美國國家標準},\; L_3\text{政府採購強制標準},\; \text{代表工具}=\text{disk wipe/crypto-erase 工具鏈},\; \text{組合可能}=\text{data-preserve 動作之「不保留」分支具身}\}$$

$$m_3 = \text{IaC 逆操作 + FinOps 清理清單（實務界慣例，非正式框架）}: \{\text{起源}=\text{雲端工程社群慣例（Terraform/AWS 白皮書）},\; L_2\text{廣採非標準化},\; \text{代表工具}=\texttt{terraform destroy}, \text{Cloud Custodian}, \text{AWS Config 孤兒偵測},\; \text{組合可能}=\text{decommission 動作之自動化骨幹}\}$$

$$\boxed{\text{無框架律觸發（部分）}: sunset\text{-}plan（跨部門溝通/排程）無任何實務框架覆蓋 — 純組織治理活動，工程社群未沉澱方法論}$$

$$\text{誠實標註}: m_1 \text{薄}（\text{一句話目的}） + m_2 \text{窄}（\text{只覆蓋 data-preserve 子集}） + m_3 \text{非正式}（\text{工具慣例非方法論}) \Rightarrow \text{三者拼接仍不構成完整 } \sigma(\text{退役}, \cdot) \text{方法論，不硬湊為單一框架}$$

## 4. ToolChoice（工具選擇律，含無框架律迭代方案）

$$\forall \text{系統型態}: \begin{cases}
\text{Web/SaaS（多租戶）} & \text{sunset-plan 重（客戶溝通/合約期限）} \to \text{decommission 輕（雲資源清單化即可）} \\
\text{嵌入式/IoT} & \text{decommission 極重（實體回收/OTA 熄燈指令）}，\text{data-preserve} \to \text{現場資料離線萃取} \\
\text{分散式/多節點} & \text{decommission = 逆序拆除依賴圖}（\downarrow\text{先拆葉節點服務}）\\
\text{ML 系統} & \text{data-preserve} \supset \text{模型權重+訓練資料血緣（比一般系統重}）
\end{cases}$$

$$\text{設計有效性指標（無框架律・sunset-plan 專屬）}: \{\text{利害關係人覆蓋率}(\%\text{已知會受影響方確認}),\; \text{緩衝期充足率}(\text{實際 vs 計畫 cutover 延遲次數}),\; \text{回滾窗口是否保留}\}$$

$$\text{迭代方案}: \text{首輪套用類 Gartner 7 步驟模板} \to \text{ss-audit L3 抽查其是否遺漏利害關係人} \to \text{postmortem 回饋更新模板（學習迴路具身，非一次定案）}$$

$$\text{優先序判斷樹}: \text{合規義務存在}(\text{個資/財務}) \to \text{優先套 NIST 800-88 等強制標準} \succ \text{內部治理慣例} \succ \text{純工具自動化（decommission 執行層）}$$

## 5. BoundaryLaw（跨元素 MECE 邊界律）

$$\text{混淆場景 ①}: \text{「將舊系統資料遷至新系統」像 } \sigma(\text{演進}, \text{治理}) \text{（migrate 子動作）} \text{但也像 } \sigma(\text{退役}, \text{紀錄})\text{（data-preserve）}$$

$$\text{操作定義層判別}: \text{目的地是「新系統的持續運行資料」} \to \text{演進·migrate}；\text{目的地是「唯讀歸檔/合規保存,不再被任何運行系統存取」} \to \text{退役·data-preserve}$$

$$\text{判準句}: \text{「此動作像演進(migrate) 但實為退役(data-preserve)，因為資料流向終點是離線歸檔而非另一運行系統的資料庫」}$$

$$\text{混淆場景 ②}: \text{「data-preserve 的資料歸檔」易被誤讀為紀錄 lens 整體搬入退役格}$$

$$\text{判別}: \text{紀錄 lens}(\text{capture→canonicalize→version→propagate}) \text{橫貫全 10 階段}；\text{退役格內的 data-preserve 只是紀錄 lens 在此階段的 } \textbf{具身}（\text{該階段的 propagate 終態=歸檔而非傳播}），\text{不是紀錄 lens 本身移入退役}$$

$$\text{MECE 驗證}: \sigma(\text{退役},\text{紀錄}) \cap \sigma(\text{演進},\text{治理}) = \varnothing \;\text{（分界=資料終態是否仍被運行系統讀寫）}$$

## 6. Compose（偏序組合分析）

$$\uparrow\text{前置格} = \sigma(\text{演進}, \cdot)：\text{PhaseReady-Gate 要求「已評估不再演進/無法演進」才進入退役決策（否則應留在演進格）}$$

$$\downarrow\text{後續格} = \varnothing（P_{10}\text{ 終點，無下一階段})；\boxed{\text{回饋弧} = \text{退役} \to \text{需求（postmortem/knowledge management）}: \text{系統遺產知識回流組織，供下一代系統的需求階段參考（何以此系統終結、教訓為何）}}$$

$$\text{孤立使用之局部優化風險}: \text{decommission 若脫離 sunset-plan 單獨執行}（\text{如僅因成本壓力立即關閉}）\to \text{跳過 data-preserve} \to \text{知識/合規性永久遺失}；\text{三動作必須順序執行，不可並行化 sunset-plan 與 decommission}$$

## 7. 四欄位草案（for SS role SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \text{①誤把退役當演進的 migrate 子步驟（跳過離線歸檔判斷）②decommission 搶跑於 sunset-plan 未完成利害關係人確認③data-preserve 誤用「保留全部」代替「依合規需求分級保留」（過度保留=治理成本失控）} \\
\text{Terminate} & \text{成功=三動作依序完成+知識回流文件存在；MaxIter=3輪（因薄格，允許擴大迭代）；FuzzyDeliver=使用者/組織明示系統已無任何運行痕跡+合規保存義務履行} \\
\text{Compose} & \text{偏序前=演進（需 PhaseReady 判斷「不可逆終止」）；偏序回饋=需求（knowledge management）；ME 警戒=禁與演進·migrate 混用同一資料流終點判準} \\
\text{SESE} & \text{Simple=三步骨架足夠簡；Effective=NIST 800-88 覆蓋合規子集；Systematic=薄格致系統性不足，需搭無框架律迭代方案補；Exhaustive=sunset-plan 側目前唯一靠組織慣例非成熟框架，誠實揭露非窮盡}
\end{pmatrix}$$

## 8. automation 等級標定

$$\text{sunset-plan}: \text{手動}（\text{跨部門決策/合約溝通不可自動化}）$$
$$\text{data-preserve}: \text{輔助} \to \text{自動化}（\text{NIST 800-88 工具鏈已成熟，分級策略仍需人工判斷）}$$
$$\text{decommission}: \text{自動化}（\text{IaC 逆操作、FinOps 清理工具已可高度自動執行，human-gate 保留於「最終確認刪除」單一按鈕}）$$

## L1 落格宣告

$$\{(\text{退役}, \text{治理}): \text{sunset-plan 決策}, \text{唯一性斷言}: \text{跨部門終止決策不落於任何其他格}, \text{依據}: \text{治理 lens}=\text{measure→assess→decide→correct 之 decide 環}\}$$

$$\{(\text{退役}, \text{紀錄}): \text{data-preserve}, \text{唯一性斷言}: \text{歸檔終態（不再被運行系統存取）唯一區別於演進·migrate}, \text{依據}: \text{§5 邊界律判準句}\}$$

$$\{(\text{退役}, \text{安全}): \text{decommission 之安全側}(\text{存取權限撤銷/憑證吊銷}), \text{唯一性斷言}: \text{對抗「系統已死但憑證未撤」之殘留攻擊面}, \text{依據}: \text{安全 lens}=\text{harden→verify→respond 循環之終態清理}\}$$

$$\{(\text{退役}, \text{品質}): \text{decommission 之驗證側}(\text{確認無殘留依賴/無服務中斷)}, \text{唯一性斷言}: \text{品質 lens 在此格具身為「終止不引發他系統失效」的驗證}, \text{依據}: \text{define-criteria→review→measure→improve 之 measure 環}\}$$

---

$$\delta(\text{I4\_r02 retire}) = \sigma(\text{退役},C_4) \to \text{sunset-plan}(\text{薄，無框架，需迭代方案}) \circ \text{data-preserve}(\text{NIST 800-88 窄框架}) \circ \text{decommission}(\text{IaC逆操作，強自動化}) \to \text{回饋}(\to\text{需求，knowledge mgmt})$$
