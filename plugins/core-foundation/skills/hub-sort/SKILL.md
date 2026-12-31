---
name: hub-sort
description: hub-sort
desc-omitted: grammar
argument-hint: "[--json]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [self-management-contract]
related: [hub-create, hub-read, hub-update, self-management-contract]
type: crud
context-cost: light
scope: core
---

# Hub Sort

## 定義
列全部中心：ACS、三座位人格、座位人格管的帳本與模板數、是否已建實體。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1:\;\text{唯讀}\;\because\text{清單由掃描產生；執 腳本}$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub sort
```

$$\delta(\text{hub-sort}) = \texttt{hub sort} \to \text{Report}$$
