---
name: hub-link
description: hub-link
desc-omitted: grammar
argument-hint: "{hub} [--seat user|discuss|develop --persona {slug}] [--acs {acs}]"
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

# Hub Link

## 定義
綁座位人格或中心 ACS。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1:\;\text{綁定前該人格須存在}\;\because\text{懸空座位使卡序失效；執 腳本 exit 3}$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub link {hub} --seat develop --persona {slug}
```

$$\delta(\text{hub-link}) = \texttt{hub link} \to \text{Report}$$
