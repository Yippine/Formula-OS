---
persona: fos
---

# formula-def.md 骨架（審閱包①：極簡 formula def）

> 樣本見 `video-review-template` 定位列。LaTeX 語法、內容中文；每段 1–3 個 `$$`，一式一義；`\text{}` 連續中文 ≤ 20 字（formula-template FormulaProseGate 口徑）。

```skeleton
---
title: "極簡 formula def：{片名}的定義／架構／流程／規則"
video: {slug}
approved: false   # 審稿勾勾（ApprovalTickLaw）：只有使用者說「審過」才由 `review_pack_gate.py approve` 改 true（記 approved_at／approved_hash；本文再改自動失效）；false＝未審，渲染鏈與排渲入口一律擋
status: draft   # draft｜approved；使用者 OK → approved 並跑 review_pack_gate.py stamp，同步 video_slate.py fdef --ok --quote
supersedes: {舊 slate.fdef ts｜無}
created: {YYYY-MM-DD}
---

## 主題
$$\text{theme}=\text{{片名主句}}：\text{{副句}}$$

## 定義（What）
$$\text{{X}}\equiv\text{{一句話本質：由哪些零件、做到什麼為止}}$$
$$\text{邊界}:\text{{相鄰概念 A}}=\ldots；\;\text{{相鄰概念 B}}=\ldots；\;\text{{X}}=\ldots$$

## 架構（空間・名詞・靜態：沒在跑也擺在那）
$$\text{Arch}=\{\underbrace{{A}}_{\text{{零件一}}},\;\underbrace{{B}}_{\text{{零件二}}},\;\ldots\}$$
$$\text{窮盡}:\forall x\in\text{{系統}}:\;x\in\{\ldots\}；\;\text{互斥}:\text{{N} 類職責兩兩不重疊}$$
$$\text{對照}:\text{{前一代／簡化版}}=\{\ldots\}；\;\text{{X}}=\ldots$$
<!-- 不是系統類題目：本段寫「不適用：{理由}」，不刪段 -->

## 流程（時間・動詞・一圈）
$$\underbrace{(\text{{入口一}}\lor\text{{入口二}}\lor\ldots)}_{\text{觸發・並列 OR}}\to\text{{步驟}}_{\text{執行零件}}\to\cdots\to\text{判}\begin{cases}\neg\text{Stop}&\circlearrowleft\ldots\\\text{Stop}&\to\ldots\to\text{停止}\end{cases}$$
$$\text{{名詞化的動詞（規劃、迴圈、觸發…）}}\equiv\text{流程的一步}\;\Rightarrow\;\text{非零件}$$
$$\text{{易混術語}}\equiv\text{{系統正名}}；\;\text{口白比喻}=\text{「{比喻}」}$$

## 規則（約束）
$$R_1:\ldots$$
$$R_2:\ldots$$

## 分類定案理由
$$\text{零件}\perp\text{流程}:\text{零件}=\text{名詞（存在）}，\text{流程}=\text{動詞（發生）}；\;\text{每個動詞由一個零件執行}\Rightarrow\text{泳道圖}=\text{架構}\times\text{流程}$$
$$\text{舊版}\{\ldots\}:\;\text{{為何不互斥／不窮盡}}（\text{首審寫：無前版}）$$

## UI 語意律（本片全幕適用）
$$\rightarrow=\text{時間先後}；\;\text{並列匯入同一節點}=\text{OR（任一即可）}；\;\circlearrowleft=\text{迴圈回邊}；\;\text{框中框}=\text{包含（無箭頭）}；\;\text{虛線}=\text{資料往來（無先後）}；\;\text{顏色}=\text{哪個零件執行}$$

## 真理
$$\text{truth}:\text{{常識}}\neq\ldots；\;\text{{X}}=\ldots$$
$$\text{轉人}:\ldots\qquad\text{夢想}:\text{{身體｜內在}（…）}$$

## 節拍／範圍
$$\text{beats}=\text{鉤子}\to\text{四面地圖}\to\text{架構}\to\text{流程一圈}\to\text{規則}\to\text{定義}\to\text{真理}\to\text{挖坑}$$
$$\text{len}\approx{m}{:}{ss}（\text{目標}\le225\,s）；\;\text{take}=\text{{總圖}}；\;\text{skip}=\{\ldots\}\to\text{各自原子主題（T-…）}$$
```

- 四段順序固定：定義 → 架構 → 流程 → 規則（template.yaml `order`）。
- `skip` 列「本片不講、但歸別的原子主題」者時寫出 T-id，確保帳本有條目（缺就 `video_slate.py add --topic … --stage idea` 登記）。
