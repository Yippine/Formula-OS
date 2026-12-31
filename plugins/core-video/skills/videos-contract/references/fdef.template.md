---
persona: fos
topic: 極簡 formula def 模板（MiniDefLaw）——使用者審片唯一格式
source: 使用者審片要求幾行內看完怎麼拍、formula 用 LaTeX 語法但內容中文（原話見 cases.ndjson，law＝MiniDefLaw）
---

# 極簡 formula def（一部片一塊，正本在發片帳本 `slate.fdef`）

$$\text{fdef}=\underbrace{\text{片名}\;｜\;\text{頻道}\;｜\;\text{片長}}_{\text{列 1}}\to\underbrace{\text{真理}=\neg X\wedge Y}_{\text{列 2}}\to\underbrace{\text{選材}=\{\text{講}\}\setminus\{\text{不講}\}}_{\text{列 3}}\to\underbrace{\text{拍點}=\text{開場}\to\cdots\to\text{收尾卡}}_{\text{列 4}}\to\underbrace{？\;\text{一題}\;(\text{預設：…})}_{\text{列 5，可無}}$$

```latex
$$\textbf{\#{n}}\;\begin{aligned}
&\text{{片名}}\;｜\;\text{{頻道}}\;｜\;{m}{:}{ss}\\
&\text{真理}=\neg(\text{{大家以為}})\wedge(\text{{其實}})\\
&\text{選材}=\{\text{{講 1}},\text{{講 2}}\}\setminus\{\text{{不講 1}},\text{{不講 2}}\}\\
&\text{拍點}=\text{{開場鉤子}}\to\text{{拍點}}\to\text{真理}\to\text{收尾卡}\\
&？\;\text{{要使用者裁的一題}}\;(\text{預設：{…}})
\end{aligned}$$
```

| 律 | 內容 |
|---|---|
| 寫入 | `video_slate.py fdef {slate id｜slug} --data '{"theme","len","truth","take","skip","beats":[],"ask","tag"}'`（欄位可放純中文或 LaTeX 片段；純文字自動包 `\text{}`）；內容一改 state 回 pending |
| 視圖 | `video_slate.py review [id…] [--state pending] [--out 檔]`：多部合一張總表、依頻道分組、檔頭 `map` 記編號→slate id；總表可重產，不是正本 |
| 裁定 | 使用者回 OK → `video_slate.py fdef {id} --ok --quote "原話"`；回「#n 改…」→ 改欄位再 review；`cfg_gate.py check` 讀 `fdef.state` 擋寫稿與渲染 |
| 上限 | aligned ≤ 5 列；中文內容、LaTeX 語法（KaTeX 可渲染）；不放出處、年份、原子 id、前備——那些在帳本 topics 與 SourceGate |
| 審閱包 | 新片與退回 fdef／逐字稿的片另產 `review-{yyMMdd}/`（`video-review-template`：formula-def 四面＋script＋review＋diagrams）；本模板的五列是它的帳本摘要，`fdef.state` 仍由本帳本管 |
| 禁 | 每部另產 `.formula.md`／`.plain.md`／長表送使用者；NL 段落；英文 formula |
