---
title: "TOC CRT：φ(E,深) rel-deep 商模參照"
tool: toc
grid: rel-deep
layer: L3
created: 2026-06-05
related: [agent-role-rel-deep, rel-deep-model-porter.formula, rel-deep-model-sd.formula]
---

# Theory of Constraints — Current Reality Tree（限制理論·現實樹）

$$\text{起源} = \{\text{Eliyahu Goldratt（1984，「目標」The Goal）},\; \text{ToC Institute 持續運作},\; \text{供應鏈/製造/醫院廣泛採用}\}$$

---

## Axiom 對應

$$\varphi(E,深)_{\text{toc}}:\; \text{任何系統的產出由最薄弱環節（根本約束）決定}$$

$$\text{TOC核心}: \begin{cases}
\text{Constraint（約束）} & \text{限制系統產出的最關鍵環節} \\
\text{Current Reality Tree (CRT)} & \text{逆向根因分析：從症狀反推根本衝突} \\
\text{「五步改善」} & \text{Identify → Exploit → Subordinate → Elevate → Repeat}
\end{cases}$$

$$\text{Layer}_4\text{映射}: \text{根本衝突（Root Conflict）} = \text{關係系統的根本依賴（約束點）}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{列出症狀（UDE，Undesirable Effects）}: \{u_1, u_2, ..., u_n\}$$

$$\text{Step}_2:\; \text{逐一問「為什麼？」}: u_i \leftarrow \text{Cause}(u_i) \leftarrow \text{Cause}(\text{Cause}(u_i)) \leftarrow \cdots$$

$$\text{Step}_3:\; \text{建立 CRT}:\; \text{用「If... Then...」連接所有因果箭頭} + \text{橢圓形推理雲（AND連接）}$$

$$\text{Step}_4:\; \text{識別核心衝突（Cloud，蒸發雲）}: \begin{cases}
\text{找出支撐多個 UDE 的共同根因} \\
\text{確認「根本衝突假設（Hidden Assumption）」}
\end{cases}$$

$$\text{Step}_5:\; \text{RootCause} = \text{根本衝突 + 隱藏假設} \to \text{Layer}_4\text{驗證問：改變它後關係性質是否改變？}$$

---

## rel-deep 映射

$$\Phi_{\text{toc}} = \begin{cases}
\text{UDE} & \mapsto \text{Layer}_1\text{（表層現象：可觀察症狀）} \\
\text{CRT 中間節點} & \mapsto \text{Layer}_2/\text{Layer}_3\text{（結構/利益互動機制）} \\
\text{根本衝突（Cloud）} & \mapsto \text{Layer}_4\text{（根本依賴：無法再問「為什麼」）} \\
\text{隱藏假設} & \mapsto \text{「改變假設 → 關係性質改變」= Layer}_4\text{驗證通過}
\end{cases}$$

$$\text{DataFlow}:\; \text{SD.out}(\text{反饋迴路圖}) \xrightarrow{\text{約束候選}} \text{TOC CRT.in}(\text{逆向根因診斷}) \to \text{根本衝突定位}$$

---

## 工具判斷律

$$\text{Select(TOC CRT)} = \begin{cases}
\text{適用} & \text{流程/生產優化場景} \wedge \text{尋找最關鍵制約點} \\
\text{適用} & \text{多症狀共存，需找共同根因（而非逐一解決表象）} \\
\text{改用 Porter} & \text{需要產業結構全貌，而非單一流程約束點} \\
\text{改用 SD} & \text{系統存在複雜動態反饋，非線性單點約束}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{ToC Institute（持續運作）；APICS CPIM 認證必考} \\
&\text{認證}: \text{Goldratt Institute；ToC Practitioner 認證} \\
&\text{工具}: \text{Flying Logic（CRT/CLD 軟體）+ Lucidchart + ThinkingDirector} \\
&\text{市場}: \text{半導體/汽車製造/醫院排程/軟體開發（Critical Chain PM）廣泛採用} \\
&\text{ROI 案例}: \text{Intel 晶圓廠 TOC 導入後 WIP 削減 30-50\%，產出率提升 20\%+；以色列 IDF 後勤 TOC 重構縮短補給週期 40\%；英國 NHS 手術等待名單 TOC 干預減少 30\% 積壓}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{假設系統存在單一瓶頸} \Rightarrow \text{複雜生態系多瓶頸共存時，Porter+SD 更合適}$$

$$L_2:\; \text{CRT 建立耗時（4-8小時）} \Rightarrow \text{快速診斷場景改用 Porter Five Forces}$$

$$L_3:\; \text{需要領域知識識別 UDE} \Rightarrow \text{缺乏系統知識時症狀清單不完整}$$

$$L_4:\; \text{TOC 強調優化現有系統} \Rightarrow \text{顛覆式創新場景需搭配 Three Horizons 補充}$$

---

$$\delta(\text{toc}) = \varphi(E,深)\text{[CRT逆向]} \to \text{UDE} \to \text{根本衝突（Cloud）} \to \text{隱藏假設} \to \text{rel-deep Layer}_4$$
