---
topic: task-run 組合文法、AutoSelect、球籍、孵化細則
---

# task-run 組合文法與自編排細則（SSOT，SKILL.md 以 StrongRef 引用）

## 一、文法與球籍

```
/task-run [-t T] [TARGET] [--sphere V[&V…]|V[|V…]] [--detach] [其餘旗標] ["目標"]
TARGET ::= ∅                      # 不指定 → AutoSelect（task-run 自己從 role／skill 池挑一到多個並編排）
         | NAME                   # kebab slug → 解析 role/skill（-r 與裸 NAME 等價）
         | "DSL"                  # 含 -> & | *( 任一運算子 → BareMode，AI 展開 def.md
         | NAME "DSL"             # 前者命名、後者種子
         | -w|-a|-r|-s TARGET     # 顯式類型；-w "DSL" ≡ -r "DSL" ≡ "DSL"
```

DSLDetect（DSL／NAME／目標判別與命名）見 SKILL.md Step 1 文法。

$$\text{SphereFilter}(\texttt{--sphere}\;V): V \in \{x \mid \exists\,\texttt{skills/\{x\}-sphere-contract}\} \cup \{normal\}；\;\texttt{\&}=\text{聯集（兩池都用）},\;\texttt{|}=\text{擇一（AI 依情境選一球）}；\;\text{不收逗號（與 FOS DSL 運算子一致）}；\;\texttt{ts}/\texttt{ss}\;\text{只作 role 名前綴，不作值}$$

$$\text{球籍}(role) = \begin{cases} \text{frontmatter } sphere \in \{thought,\;system\} & \text{agent-role（手標，必填）} \\ \bigcup\,\text{球籍(節點)} & \text{workflow-role（由節點推導；frontmatter 可省，有標而與推導不符以推導為準；混合球＝多值集合）} \\ normal & \text{未標} \end{cases}$$

$$\text{候選池}(V) = \{r \mid \text{球籍}(r) \subseteq V\}\;\cup\;\{x\text{-sphere-contract} \mid x \in V\}；\;\texttt{--sphere}\;\text{只作用於 AutoSelect 與 AI 撰寫 DSL，顯式單一 NAME 不受影響（附一行提示）}；\;\text{球籍不在 }V\text{ 的 role 執行中可「變卦」改用，但須在 Confirm 註明理由}$$

## 二、AutoSelect 細則

$$\text{PhaseInfer}（V=\emptyset\text{ 時的偏好，非排除}）: \begin{cases} \text{調研／分析／比較／抉擇／根因} & \to thought\;\text{優先（ts-* 與 16 格 role）} \\ \text{需求／架構／實作／整合／測試／部署／維運／安全審查} & \to system\;\text{優先（ss-* 軸 role）} \to \text{StackDetect}（\text{h22 已注入 ⟪stack-pack⟫ 行則直接採用；否則跑 }\texttt{system-sphere-contract/scripts/stack\_detect.py --root .}\text{，下游在已安裝 core-foundation 包內，禁只 Glob repo 內 }\texttt{skills/}\text{（下游 repo 無此目錄）}） \to \text{命中棧之 }mount\_table\text{ 該格 skill 併入候選}＋entry\;\text{audit 為驗證節點（FAIL→checks.yaml 修復 skill→重審，見該 audit RepairLoop）} \to \text{StackGate} \\ \text{其餘} & \to \text{全池} \end{cases}$$

$$\text{StackGate（機械閘）}: \text{StackDetect 命中} \wedge \text{PhaseInfer}\in system \to \texttt{stack\_detect.py --plan --phase \{階段\}}\text{ 產出之 }\texttt{stack:}\text{ 區塊原樣寫進 def.md frontmatter（子代理據此掛格，免再偵測）} \wedge \text{DSL 以 }entry\text{ 收尾（其後只准 commit／human-gate 等非同棧節點）} \to \text{寫完跑 }\texttt{stack\_detect.py --check-def \{def.md\}}\text{，退出碼 2} \to \text{Gate Fail 改 def 重檢}；\;entry\;\text{FAIL} \to \texttt{repair\_loop.py next}\;\text{排待修佇列} \to \text{修復 skill（Skill 工具正式調用）} \to \text{重審，同項連 3 輪轉人工}$$

$$\text{NLEntry}: \text{只說「請調研／排查／優化／開發」而未給旗標} \to \text{等同 }\texttt{/task-run}\;\text{（TARGET=}\emptyset\text{）}\to \text{AutoSelect}；\;\text{路由表＝}\texttt{.claude/trigger-map.md}\;\text{動詞分流}；\;\text{機械提示＝}\texttt{hooks/h22\_sphere\_route.py}\;\text{（UserPromptSubmit 偵測動詞即注入偏好球＋StackDetect 命中棧；}\texttt{/task-run}\text{ 未帶 }\texttt{--sphere}\text{ 亦注入命中棧）}$$

## 三、孵化細則

$$\text{HatchClassify（孵化形態不綁來源旗標）}: upgrade\_candidate \to \text{AI 依 def 形狀建議} \begin{cases} \text{單一視角／單步推理} & \to \text{agent-role} \\ \text{多節點編排（Sequential／Parallel／Branch／Loop）} & \to \text{workflow-role} \\ \text{確定性程序產出檔案、使用者會直接呼叫} & \to \text{skill} \end{cases} \to \text{附一行理由交 user Y}；\;\text{當初 }\texttt{-a}/\texttt{-w}/\texttt{-s}\;\text{只決定 def.md 落哪個子目錄}$$

$$\text{HatchSurface（主動提出，禁靜默）}: \begin{cases}\text{同 task 同 def 第 2 輪 satisfied} & \to \text{執行 task-run 的 CCS 於 Confirm 當場提出孵化建議（形態＋理由）} \\ \text{跨 task 同形 DSL（節點序列正規化後相同）第 3 次} & \to \text{同上；掃描＝}\texttt{scripts/hatch\_scan.py} \\ \text{AdHocMode 跑非現成 role 的 DSL} & \to \text{append }\texttt{.ai-core/tasks/\_adhoc-dsl.jsonl}\;\{ts,dsl,goal\}\;\text{納入跨 task 計數} \\ \text{收尾} & \to \texttt{task-next}／\texttt{session-next}\;\text{再列一次未裁候選}\end{cases}$$

## 四、ModeLaw（四種執行模式的邊界、選用、互轉；唯一正本，角色檔只寫自己的做法）

| 模式 | 改什麼 | 人什麼時候審 | 沒回應 | 什麼時候停 | 執行目標 |
|---|---|---|---|---|---|
| 審核式 `review` | 不改，只出方案 | 做之前 | 不做 | 方案交出 | 不綁 |
| 迭代式 `iterate` | 這次的成果＋其定義 | 做完後 | 照做 | 一輪做完 | 不綁 |
| 目標式 `goal` | 成果，重複 `iterate` 到達標 | 達標後 | 續做 | 達標∨續開次數用完∨監督判失效 | 必綁 |
| 演進式 `rsi` | 產生成果的能力（skill、hook、workflow、role、球、策略方法） | 達標後；提案項在做之前 | 授權內續做，提案項不做 | 能力分數達標∨同 `goal` | 必綁 |

$$goal=\text{Bind}(G,N)\circ iterate^{*}；\;rsi=goal\,(\text{對象}=\text{能力})\oplus\text{獨立評分}\oplus\text{留或退}；\;\text{模式}\perp\texttt{work\_mode}\text{（三值不變；goal、rsi 項標 }iterate\text{）}；\;observe=\text{還不做，非第五種}$$

$$\text{「沒回應」}=\text{使用者沒看到或整則未回}\Rightarrow review\text{ 項不動工}；\;\text{回了那則但漏提某項}\to\text{UnmentionedLaw（work-mode.formula）}$$

**ModePick（TARGET=∅ 的執行項；AI 自選，使用者不必寫 `-w`；WorkModeGate 先過，由上往下首個命中）**

$$\text{ModePick}(x)=\begin{cases}
\text{不選模式，走第二節角色池} & x\text{ 只要調研、分析、比較，不改東西}\\
review & x\text{ 未核可}\wedge\big(\text{待批}\vee\text{標 }review\vee\text{NeverFree}\vee\text{提議新增 skill／hook／設定}\vee\text{放寬人審或閘}\vee\text{AI 自提的 FOS 改動 Tier}\ge L1\big)\\
rsi & \text{對象}=\text{可重用能力}\wedge(\text{使用者要求改善它}\vee\texttt{gap\_ledger}\text{ 同鍵}\ge3)\wedge\text{評分可重跑且先於本輪改動}\wedge\text{可退回}\\
goal & \text{終點能用指令判定}\wedge\text{預估}\ge2\text{ 段才做得完}\\
iterate & \text{其餘}
\end{cases}$$

$$\text{使用者交辦過的事}=\text{已核可（NF3 不重問）}；\;\text{Tier}=\texttt{session-next/references/self-improve.formula.md}；\;\text{只缺評分}\to\text{先 }iterate\text{ 建評分，再判 }rsi；\;\text{文字出現「rsi／演進」}\not\Rightarrow\text{選 }rsi；\;\text{選定}\to\text{def.md 或 T1 記一行 }\texttt{mode: X（命中條件）}$$

$$\text{AutoBind（自選 goal／rsi 才適用）}\Leftarrow\text{本卡現任開發端}\wedge\text{目標文字取自使用者原話或已核可項}\wedge\text{卡上無現行目標}\wedge\text{評分指令已預跑且未達標}\wedge \text{本卡生效總額}\le\texttt{relay.max\_auto}\;\to\texttt{bind … --auto}\to\texttt{check-set}；\;\text{卡上已有目標}\to\text{沿用，}\neg\text{追加}；\;\text{任一不符}\to\text{改走 }iterate\text{ 一輪，回報差哪一條}；\;\text{要更多次數}\to\text{中心核定}$$

| 互轉 | 條件 |
|---|---|
| `review`→其餘三種 | 核可後重跑 ModePick，沿用同一份報告 |
| 任一→`review` | 冒出未核可的子項：只拆該子項，其餘續做 |
| `iterate`→`goal` | 一輪不夠∧終點能用指令判定 |
| `goal`→`rsi` | 缺口出在能力∧`rsi` 條件成立；同一目標不重綁，能力分數放該項的 `item_check` |
| `rsi`→`goal` | 能力分數達標，只剩原任務 |
| `rsi`→`iterate` | 評分失效且修不回，或只剩單次修補 |

$$\text{互轉}\not\Rightarrow\{\text{重置次數},\text{覆蓋裁決},\text{清空目標},\text{換掉已鎖判準}\}$$
