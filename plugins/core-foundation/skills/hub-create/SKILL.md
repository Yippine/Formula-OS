---
name: hub-create
description: hub-create
desc-omitted: grammar
argument-hint: "[{hub}] [--title 名稱] [--goal 目標] [--keyword 判準詞] [--mount 專案目錄]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [self-management-contract, hub-ledger]
related: [hub-read, hub-update, hub-archive, self-management-contract]
type: crud
context-cost: light
scope: core
---

# Hub Create

## 定義
建立中心：人格、ACS、中心卡、主線段、卡檔、帳本一次建齊。中心實體的定義、共通規則、回傳碼＝`self-management-contract`〈HubEntity〉。

## 規則
$$R_1:\;\text{預設走 hub\_init.py，既有檔一律跳過；先乾跑看清單再加 }\texttt{--apply}\text{；中心名省略＝}\texttt{main}\;\because\text{手動拼多個指令會漏檔；執 腳本}$$

## 架構
入口腳本見下方指令；共用說明 `self-management-contract`，本檔只寫這個動作自己的部分。

## 流程
```bash
xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }
python3 "$(xpkg hub-ledger scripts/hub_init.py)" {hub} --title "{名稱}" --goal "{目標}" --mount {專案目錄} --apply   # --mount：連結 .ai-core 並寫進 .gitignore；專案沒有它，中心人格與提醒不動作
```

座位人格與 ACS 都已自備、只要建中心卡時，才直接用底層引擎：

```bash
python3 "${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/scope_entities.py" hub create {hub} --acs … --user … --discuss … --develop …
```

$$\delta(\text{hub-create}) = \texttt{hub\_init.py}(\text{乾跑}\to\texttt{--apply}) \to \text{Report}$$
