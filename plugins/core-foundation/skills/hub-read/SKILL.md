---
name: hub-read
description: hub-read
desc-omitted: grammar
argument-hint: "{hub}"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [self-management-contract]
related: [hub-create, hub-update, hub-archive, self-management-contract]
type: crud
context-cost: light
scope: core
---

# Hub Read

## 定義
中心卡全貌：座位人格（存在否）、各座位管的帳本與模板（掃描產生）、中心自有設定鍵、設定索引 settings、_asym。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1:\;\text{唯讀；查無先看 }\texttt{hubs/archived/}\text{，三態回報}\;\because\text{封存}\ne\text{不存在；自律}$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub read {hub}
```

$$\delta(\text{hub-read}) = \texttt{hub read} \to \text{Report}$$
