---
name: self-projection
description: "自我投影唯讀 view：我是誰/此刻/最熟/在做/學到（SOUL⊕DEPTH⊕Ω 動態生成，不落檔）。觸發：你最近在忙什麼/你是誰/自我介紹。"
argument-hint: "[--top N]"
user-invocable: true
blocked-by: []
blocks: []
references: [emotion-contract, memory-contract]
related: [entity-recall, entity-recommend]
type: tool
layer: 4
context-cost: light
scope: core
---
# Self Projection（自我投影唯讀 view）
## 定義
$$\text{SelfProjection} = \text{Bash}(\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/self\_projection.py [--top N]}) \to \text{以投影為據、用 NL 自然回答（M}_2\text{ 律：不逐字唸 view）}$$
## 規則
$$R_1: \text{view 只在 stdout 生成，不落檔}；\;∵\;\text{落檔會形成第四自我真相分裂}；\;\text{hooks/self\_projection.py}$$
$$R_2: \text{五段} = \text{我是誰(SOUL)} \oplus \text{此刻(mood)} \oplus \text{我最熟的(DEPTH top)} \oplus \text{在做什麼}(\Omega\;in\_progress) \oplus \text{最近學到(memory 最新)}$$
## 架構
`hooks/self_projection.py [--top N]`（SOUL⊕DEPTH⊕Ω⊕memory 唯讀）；來源契約 `emotion-contract`、`memory-contract`；相鄰 `entity-recall`、`entity-recommend`
> **非 CRUD 豁免註記**：本 skill 非 `self-{六原子}`，不違 skills-contract ExceptionDirs 禁止令——它不管理 `self/` 實體，只讀出投影（critic M-c 裁定的 SELF.md 替代：view 不落檔，防第四自我真相分裂）。消費者：使用者自我敘事提問、E06 自我敘事探針。
## 流程
$$\delta(\text{self-projection}) = \text{投影生成}(\text{五段唯讀，stdout only}) \to \text{NL 化答覆}；\text{ExceptionDirs 豁免}(\text{非 CRUD、不落檔})$$
