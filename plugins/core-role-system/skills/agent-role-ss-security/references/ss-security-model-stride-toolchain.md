# Model Ref F3：STRIDE + SAST/DAST/SCA 工具鏈（威脅建模 × 掃描自動化）

$$\text{歸屬}: \text{agent-role-ss-security} \to \text{ToolChoice}\;F_3\;\text{（方法+工具落地層）}$$

## 核心主張

$$\text{STRIDE 分類法} \xrightarrow{\text{設計期}} \text{驗證期工具化}(\text{SAST/DAST/SCA})$$

STRIDE = Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege。這是 threat-model 步的分類詞彙，非驗證期工具；SAST/DAST/SCA 才是 verify 步的自動化落地。四者沿 lens 四段一一對應，非互斥可全鏈組合。

## STRIDE × lens 對應

| STRIDE 類別 | 對應威脅本質 | 常見緩解落點（harden 步）|
|---|---|---|
| Spoofing | 身份冒用 | 身份驗證、憑證強化 |
| Tampering | 資料竄改 | 完整性校驗、簽章 |
| Repudiation | 抵賴 | 稽核紀錄、不可否認性 |
| Information Disclosure | 資訊洩漏 | 加密、存取控制 |
| Denial of Service | 服務阻斷 | 限流、備援 |
| Elevation of Privilege | 權限提升 | 最小權限、邊界檢查 |

## verify 步三層工具

$$\text{SAST}(\text{靜態}) \perp \text{DAST}(\text{動態黑箱}) \perp \text{SCA}(\text{供應鏈依賴})\quad\text{三者對手模擬層次不同，非互斥可全鏈組合}$$

- SAST（Static Application Security Testing）：原始碼靜態掃描，落於實作/驗證格；不可與 DAST 合併（靜態 vs 動態對手模擬層次不同）。
- DAST（Dynamic Application Security Testing）：執行期黑箱模擬，補 SAST 之靜態盲區，落於驗證格。
- SCA（Software Composition Analysis）：第三方依賴/供應鏈漏洞掃描，落於實作~部署格，非自研程式碼掃描。

## L3 業界存活層

$$\text{L}_3\;（\text{STRIDE 為 Microsoft SDL 原生方法，業界事實標準；SAST/DAST/SCA 為 CI/CD 標配}）$$

## L3 商業存活（具體工具/流程，僅此節可含具體名）

- 威脅建模白板/工具（設計期）：常見如結構化白板協作或專屬威脅建模工具，產出信任邊界圖 + 威脅清單。
- SAST 掃描器：整合於 CI pipeline，於 PR/commit 階段自動觸發。
- DAST 掃描器：對 staging/預發布環境執行黑箱掃描。
- SCA 掃描器：解析依賴樹，比對已知 CVE 資料庫（CVE 清單本身屬技術棧特化件，禁入 role 正文，僅可掛此節或掛具體格）。
- DSOMM（OWASP DevSecOps Maturity Model）：五階段（Initial→Managed→Defined→Automated→Optimized），可作為此元素 automation 屬性的外部成熟度量尺。

## 組合可能性

STRIDE 提供 threat-model 步的分類詞彙；SAST/DAST/SCA 提供 verify 步的自動化落地；分散式/多節點系統可將 STRIDE 擴充至 CI/CD pipeline 元件間信任邊界（非僅應用層資料流）。

related: agent-role-ss-security（本體）、ss-security-model-samm（成熟度光譜兄弟件）、ss-security-model-ssdf（合規底線兄弟件）
