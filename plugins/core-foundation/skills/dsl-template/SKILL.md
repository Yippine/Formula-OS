---
name: dsl-template
description: "Skill Pipeline DSL 文法文件格式：W3C EBNF 產生式＋每式一句語意＋約束標註，可 parse、可 transpile。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, workflows-contract, formula-contract]
related: [text-to-template, formula-template, workflow-dsl-transpiler, formula-to-dsl, dsl-to-formula]
type: template
context-cost: light
iteration: converge
scope: core
---
# dsl-template（DSL 文法）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | DSL 文法文件、def.md／workflow body 的 Pipeline DSL |
| 讀者 | AI＋transpiler |
| 定位 | 文法＋語意 |
| 目標 | 可 parse、可 transpile |
| 執行語意 | 留 workflows-contract（DataFlow、PhaseReady、Transpile）；本模板只管文法怎麼寫。不另建 dsl-contract（DSL 律在 workflow 以外復現 ≥ 3 次再依晉升律開） |
## 規則
$$R_1:\;\text{第一段宣告方言（W3C EBNF）、產生式編號且不重用；∵ 編號可被引用；執行者＝自律}$$
$$R_2:\;\text{語法與語意分兩節，每個產生式一句執行規則（誰執行、資料怎麼流、失敗怎樣）；∵ 可 parse 且可 transpile；執行者＝自律}$$
$$R_3:\;\text{約束獨立標註 `[WFC: …]` 結構約束與 `[VC: …]` 有效性約束，對應 workflows-contract 律名；∵ 語意單一出處；執行者＝自律}$$
$$R_4:\;\text{railroad 圖若附必由文法自動產生，不手畫；∵ 手畫必與文法漂移；執行者＝自律}$$
## 架構
references＝templates-contract／workflows-contract／formula-contract；執行語意（DataFlow、PhaseReady、Transpile）歸 workflows-contract，轉譯歸 workflow-dsl-transpiler。
## 流程
## 骨架
```
# {DSL 名} 文法

> 方言：W3C EBNF（XML 1.0 記法）

## 語法
[1] pipeline ::= step ( '->' step )*
[2] step     ::= node | parallel | choice | loop
…

## 語意
[1] pipeline：依序執行；前驅 `> path` 自動成為後繼預設輸入（Forward Rule）。
[2] step：…

## 約束
[WFC: PhaseReady]   …（對應 workflows-contract 律名）
[VC: DataFlow 顯式] …
```
## 現行 Skill Pipeline DSL（自 workflows-contract §二 整理；合約 P5 改指向本節）
```
[1]  pipeline  ::= step ( '->' step )*
[2]  step      ::= parallel
[3]  parallel  ::= choice ( '&' choice )*
[4]  choice    ::= ( '(' cond ')' '->' )? unit ( '|' unit )*
[5]  unit      ::= loop | node | '(' pipeline ')'
[6]  loop      ::= '*(' pipeline ',' S? 'until:' S? until ')' ( '@ephemeral' )?
[7]  until     ::= cond | 'human'
[8]  node      ::= name '(' args? io? ')' backend?
[9]  io        ::= ( '<' path )* ( '>' path )?
[10] backend   ::= '[sub]' | '[wjs]'
[11] name      ::= [a-z0-9] [a-z0-9-]*
```

| 產生式 | 語意（一句） | 約束 |
|---|---|---|
| [1] | `->` 依序執行 | Forward Rule：`A(>p) -> B` ⇒ B 預設輸入＝p |
| [3] | `&` 同時執行，全部完成才繼續 | 並行合流須顯式 `<`（[VC: DataFlow 顯式]） |
| [4] | `(cond) -> A \| B` 條件成立走 A，否則 B | — |
| [6] | `*(A, until: …)` 重複到條件成立 | L1 自主迴圈必標 `@ephemeral`；需 durable 升 `[wjs]` |
| [8] | 任一 skill 名稱（含 agent-role-*、contract） | 預設 main session 執行 |
| [10] | `[sub]`＝subagent（depth ≤ 3）；`[wjs]`＝Workflow tool | `[wjs]` ⊥ `[sub]`（`node[wjs][sub]` 非法）；[WFC: PhaseReady] |
## 反例
- ✗ 只用一段散文描述「可以用箭頭串、用 & 並行」，沒有產生式
- ✗ 語意寫在產生式行尾註解裡、和語法混在一起
## 自檢
把「語法」一節丟給 parser 產生器，能不能直接產出可用的 parser？

$$\delta(\text{dsl-template})=\text{EBNF 語法}\perp\text{逐式語意}\perp\text{約束標註}\to\text{transpile}$$
