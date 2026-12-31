---
name: hub-archive
description: "封存中心至 archived/。Archive ≠ Delete。User-only。"
argument-hint: "{hub} --yes"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [self-management-contract]
related: [hub-create, hub-read, hub-update, self-management-contract]
type: crud
context-cost: light
destructive: true
scope: core
---

# Hub Archive

## 定義
封存中心：中心卡移到 `hubs/archived/`（舊位置 `config/hubs/` 一併移），卡序與 h34 不再認得它。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1:\;\text{User-only；移到 archived/ 不刪，僅使用者以 }\texttt{--yes}\text{ 觸發}\;\because\text{誤封代價高；執 腳本 exit 5}$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub archive {hub} --yes
```

$$\delta(\text{hub-archive}) = \texttt{--yes} \to \texttt{hub archive} \to \text{Report}$$
