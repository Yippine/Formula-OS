---
name: browser-verify
description: "Playwright 真瀏覽器 E2E 驗收：現場撰寫腳本→執行→截圖＋斷言＋console 錯誤→報告。Trigger：驗收、UI測試、E2E、browser verify。"
layer: 3
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [web-fetch-dynamic]
related: [web-fetch-dynamic, frappe-test-run]
scope: tool
---

# browser-verify
## 定義
$$\text{BrowserVerify} = \text{EnvCheck} \to \text{TargetResolve} \to \text{ProfileSelect} \to \text{AssertPlan} \to \text{ScriptGen} \to \text{SafetyGate} \to \text{Run} \to \text{Report}$$

$$\text{分工}: \text{WebFetchDynamic}(\text{唯讀抓取}) \perp \text{BrowserVerify}(\text{互動操作} + \text{斷言驗收})$$

$$\text{AcceptanceLaw 銜接}: \text{BrowserVerify} = \text{AI 自動驗證（前半機械化）};\quad \text{最終 UI 驗收仍歸 user}$$
## 規則
$$R_1:\;\text{production 寫入操作 }\text{ABORT 並問使用者；dev／}\text{staging 才允許}；\;∵\;\text{驗收不得汙染正式資料}；\;\text{執行者}=\text{自律（Step 6 SafetyGate）}$$
$$R_2:\;\text{BrowserVerify＝AI }\text{自動驗證，最終 UI 驗收歸 user}；\;∵\;\text{AcceptanceLaw 兩段式}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；AI 現場以 Playwright 生成腳本；與 web-fetch-dynamic 分工（唯讀抓取 ⊥ 互動斷言）
## Step 1: EnvCheck
$$\text{CheckResult} = \begin{cases}
\texttt{python3 -c "import playwright"} \to \text{OK} & \to \text{繼續} \\
\text{NOT\_FOUND} & \to \texttt{pip install playwright \&\& playwright install chromium}
\end{cases}$$
## Step 2: TargetResolve
$$\text{Target} \in \{\text{URL}, \; \text{本地 dev server}, \; \text{Frappe site}\}$$

$$\text{本地 dev server}: \text{先確認已啟動}(\text{port listening}) \to \begin{cases} \text{已啟動} \to \text{繼續} \\ \text{未啟動} \to \text{提示使用者先啟動} \end{cases}$$
## Step 3: ProfileSelect
$$\text{Profile} = \begin{cases}
\text{clean context}（\text{預設}） & \to \texttt{browser.new\_context()} \\
\text{persistent 登入態} & \to \texttt{launch\_persistent\_context(user\_data\_dir=profile)}
\end{cases}$$

$$\sim[\texttt{launch\_persistent\_context}] \wedge \text{persistent 需求} \to \text{錯誤}（\texttt{new\_context} \text{不支援 user\_data\_dir 登入態延續}）$$
## Step 4: AssertPlan
$$\text{AssertPlan}(\text{驗收條件}) \to \text{MECE}\{\text{存在性}, \text{內容}, \text{互動後狀態}, \text{console 無錯}\}$$

從使用者提供的驗收條件逐條推導斷言，四類缺一不補（除非該類與驗收條件無關）。
## Step 5: ScriptGen
$$\text{Script} = \text{Playwright sync Python} \to \text{Write}(\texttt{scratchpad}/\text{browser-verify-\{ts\}.py})$$

$$\text{ScratchpadLaw}: \text{腳本與截圖} \notin \text{repo};\quad \text{輸出目錄可用 } \texttt{-o} \text{ 覆蓋}$$

$$\forall \text{關鍵步驟} \to \texttt{page.screenshot(path=...)} ; \quad \text{Capture}(\text{console error}) \oplus \text{Capture}(\text{failed requests})$$

```python
console_errors, failed_requests = [], []
page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
page.on("requestfailed", lambda req: failed_requests.append(req.url))
```
## Step 6: SafetyGate
$$\text{寫入操作}(\text{表單送出} \mid \text{刪除}) \to \begin{cases}
\text{dev} \mid \text{staging} & \to \text{允許} \\
\text{production} & \to \text{ABORT，詢問使用者確認}
\end{cases}$$
## Step 7: Run
$$\text{Mode} = \begin{cases}
\text{預設} & \to \texttt{headless=True} \\
\texttt{--headed} & \to \texttt{headless=False}（\text{可視化除錯}）
\end{cases}$$
## Step 8: Report
$$\text{Report} = \text{斷言表}(\text{pass}/\text{fail}) \; \| \; \text{截圖路徑清單} \; \| \; \text{console 錯誤摘要}$$

$$\text{EvidenceLaw}: \text{以截圖/輸出產物為準，禁憑空宣稱通過}$$

$$\text{FakePassLaw}（260813\;\text{r06 翻案，R7-03／R7-04}）: \begin{cases} \text{DOM 斷言} \neq \text{使用者所見} & \to \text{每項附截圖，視覺項以截圖判} \\ \text{首測 FAIL} & \to \textbf{禁}\;\text{換定位／放寬斷言重測翻成 PASS}；\text{翻案須附 FAIL 與 PASS 雙圖＋改了什麼} \\ \text{資料層假象} & \to \text{先查資料層（API／DB 真有該筆）再驗畫面，兩層都過才算} \\ \text{API／DB 通過} & \neq \text{UI 完成}；\text{宣稱 UI 完成必經本 skill 真點擊} \end{cases}$$

$$\exists \text{fail} \to \text{建議轉} \; \texttt{debug-loop}$$

$$\text{報告尾註}: \text{「AI 自動驗證通過} \neq \text{驗收完成，最終 UI 驗收歸 user（AcceptanceLaw）」}$$

---

$$\delta(\text{browser-verify}) = \text{EnvCheck}(\text{playwright}) \to \text{TargetResolve}(\text{URL}/\text{dev}/\text{Frappe}) \to \text{ProfileSelect}(\text{clean} \mid \text{persistent}) \to \text{AssertPlan}(\text{MECE 四類}) \to \text{ScriptGen}(\text{scratchpad only}) \to \text{SafetyGate}(\text{prod} \wedge \text{寫入} \to \text{ABORT}) \to \text{Run}(\text{headless} \mid \text{headed}) \to \text{Report}(\text{pass}/\text{fail} + \text{截圖} + \text{console}) ;\quad \text{AcceptanceLaw}: \text{AI 驗證} \neq \text{最終驗收}$$
