# session-send T3 分段 turn 範本（Step 3 AppendTurn）

$$T3_j = \begin{cases}
\texttt{⟨\{src\}|\{mode\}|seg \{j\}/\{m\}⟩} & \text{檔頭（src = writer\_id）} \\
\texttt{> \{原話段 j，逐字\}} & \text{VerbatimLaw：不改一字} \\
\texttt{+ \{補充 ≤3 行\}} & \text{可省；--verbatim 無此行；討論端置於}\;\texttt{\#\# 我和使用者討論如下（參考）}\;\text{下（sessions-contract §十九 送件形狀）}
\end{cases}$$

$$\text{mode} = \begin{cases}
\texttt{--verbatim} & \to \text{只有 }\texttt{>}\text{ 原話，無 }\texttt{+} \\
\text{預設} & \to \texttt{>}\text{ 原話逐字} + \texttt{+}\text{ 補充（≤3 行，可省）} \\
\texttt{--compact} & \to \text{原話壓成 formula} + \texttt{+}\text{ 補充；}\text{資訊守恆律：不得丟語意或細節}
\end{cases}$$

