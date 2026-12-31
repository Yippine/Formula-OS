---
name: hub-update
description: hub-update
desc-omitted: grammar
argument-hint: "{hub} --set key=json --as {persona} [--asym 理由]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [self-management-contract]
related: [hub-create, hub-read, hub-archive, self-management-contract]
type: crud
context-cost: light
scope: core
---

# Hub Update

## 定義
改中心設定鍵。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1\,\text{HubSettingsLaw}:\;\text{中心卡 }\texttt{settings}=\text{本中心所有設定索引（檔＃段｜owner 座位人格｜scope，}\texttt{\{hub\}}／\texttt{\{hub.seats.*\}}\text{ 佔位、兩中心同值）；改有索引的鍵須 }\texttt{--as \{owner 人格\}}\text{（本中心 user 座恆可），否則 exit 6}；\;\text{改完}\to\text{出「⊢ 你：設定已改（前後差異一句話）」}\to\text{照抄進該中心下一輪 T1}\to\texttt{scope\_lint.py setting-notice \{hub\} --source \{acs:turn\}}\;(\text{未記前 S8 亮紅；pinned 標 notice=none、plain\_template 走 S7})$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
新鍵只加一個中心會被拒（exit 4），除非 `--asym` 寫理由（記入 _asym），或各中心各改一次。

```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub update {hub} --set k=v --as {persona}
```

$$\delta(\text{hub-update}) = \texttt{hub update} \to \text{通知} \to \text{Report}$$
