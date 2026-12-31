---
name: heartbeat-read
description: "唯讀健檢 OS 排程心跳全鏈：排程存在→帳本解讀→gate dry-run→上次真跑距今。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [ai-core-loop, heartbeat-update]
related: [heartbeat-update]
type: tool
context-cost: light
disable-model-invocation: false
scope: domain
domain_tag: windows
---

# heartbeat-read
## 定義
$$\text{Goal} = \text{三層檢查序}(\text{存在} \to \text{跑成功} \to \text{寫對地方})\;\text{一鍵健檢，唯讀不改任何系統態}$$

> 心跳全鏈：Windows Task Scheduler（`AI-Core-Heartbeat` 每2h + `AI-Core-Heartbeat-Anchor` 06:35）
> → `.claude/scripts/ai-core-heartbeat.ps1`（wsl.exe 絕對路徑律 + Sysnative 保護 + null fail-open）
> → `wsl.exe` → `.claude/hooks/heartbeat_gate.py`（四判準零 token 短路閘）→ 過閘才 `claude -p --model haiku` 單輪巡檢。
> 帳本：`.claude/state/heartbeat.log`（JSONL，事件：wrapper_start/heartbeat_gate/skip/run_start/fire/wsl_launch_fail/gate_null_failopen）。
## 規則
$$R_1:\;\text{本 skill 唯讀，不改排程、log、設定}\;\text{∵ 診斷不得改變被診斷物｜執 自律}$$
$$R_2:\;\text{schtasks 輸出一律先 | tr -d 0 與 CR 再解析}\;\text{∵ big5 亂碼與空字元會致誤判｜執 自律}$$
$$R_3:\;\text{判定依 log 事件類別：wsl\_launch\_fail 與只有 wrapper\_start 為卡點；skip 為合法省 token}\;\text{∵ 把正常 skip 當故障會誤報｜執 自律}$$
$$R_4:\;\text{僅在逾 6h 無 fire 且無近期 gate 事件時判故障，並導向 heartbeat-update}\;\text{∵ 避免以單一訊號下結論｜執 自律}$$
## 架構
`AI-Core-Heartbeat`／`AI-Core-Heartbeat-Anchor`（schtasks）→ `ai-core-heartbeat.ps1` → `wsl.exe` → `heartbeat_gate.py` → `.claude/state/heartbeat.log`；修復交 heartbeat-update，常駐迴圈見 ai-core-loop
## Step 1: 排程存在性（第一層：存在）
$$\text{Exists} = \texttt{schtasks /query /tn "AI-Core-Heartbeat" /v /fo list} \;\wedge\; \texttt{schtasks /query /tn "AI-Core-Heartbeat-Anchor" /v /fo list}$$

> WSL 側查詢用 `/mnt/c/Windows/System32/schtasks.exe`；輸出常含 big5 亂碼，MUST 過濾：`| tr -d '\0\r'`。
> 讀取欄位：`狀態`（啟用/停用）、`上次執行時間`、`上次執行結果`（Last Run Result，0=成功）、`下次執行時間`。
## Step 2: 帳本解讀（第二層：跑成功）
$$\text{LedgerRead} = \text{讀 } \texttt{.claude/state/heartbeat.log}\;\text{最近 N 筆（預設 N=20）} \to \text{依 event 分類統計}$$

$$\text{判讀矩陣} = \begin{cases}
\exists\;wrapper\_start\;\text{近期} & \to \text{ps1 有被排程叫起} \\
\exists\;wsl\_launch\_fail\;\text{近期} & \to \textbf{危} \;\text{wsl.exe 未啟動（絕對路徑/Sysnative 律失效候選）} \\
\exists\;gate\_null\_failopen\;\text{近期} & \to \text{wsl 進程未起但已 fail-open 補跑，仍須查根因} \\
\text{只有 } wrapper\_start\;\text{無 } heartbeat\_gate & \to \textbf{危}\;\text{wsl 側 bash 未執行到 python3（第三層「寫對地方」失效）} \\
\exists\;heartbeat\_gate(decision{=}skip)\;\text{連續多筆} & \to \text{正常短路（四判準皆否），非故障}
\end{cases}$$
## Step 3: Gate Dry-run（獨立於排程，直接驗證判準邏輯）
$$\text{DryRun} = \texttt{python3 "\$H/heartbeat\_gate.py"; echo \$?} \to \begin{cases} 0 & \text{該跑（列出 reasons）} \\ 1 & \text{短路（reasons 為空）} \end{cases}$$

> 此步驟本身會 append 一行真實帳本（gate 腳本設計如此），健檢報告須註明「本次 dry-run 已計入帳本」，不算污染，是 gate 既有副作用。
## Step 4: 上次真跑距今

$$\text{LastFire} = \max\{ts : event = heartbeat\_fire\} \to \text{距今時數} \;\text{vs}\; \text{HEARTBEAT\_MAX\_GAP\_HOURS}(=6)$$

$$\text{健康判定} = \begin{cases}
\text{距今} \leq 6h \vee \text{存在合理 skip 序列（gate reasons 全空且 gap 未超）} & \to \text{健康} \\
\text{距今} > 6h \;\wedge\; \nexists\;\text{近期 gate 事件} & \to \textbf{異常}\;\text{（排至第三層檢查序回頭定位）}
\end{cases}$$

## Step 5: 輸出健康報告

```
🩺 heartbeat-read 健檢
排程存在: AI-Core-Heartbeat={狀態/上次結果} | Anchor={狀態/上次結果}
帳本近況（最近 {N} 筆）: wrapper_start×{a} gate×{b}(run:{r}/skip:{s}) fire×{c} fail×{d}
Gate dry-run: exit={0|1} reasons=[{...}]
上次真跑（heartbeat_fire）: {ts}（距今 {Xh}）
判定: {健康 | 異常：{定位於三層檢查序第幾層}}
建議: {若異常 → 導向 heartbeat-update 對應修復項；若健康 → 無需動作}
```

---

$$\delta(\text{heartbeat-read}) = \text{三層檢查序}[\text{Exists（schtasks 雙任務)} \to \text{LedgerRead（heartbeat.log 分類判讀矩陣）} \to \text{DryRun（gate exit code）}] \to \text{LastFire（gap vs 6h)} \to \text{健康報告（異常時導向 heartbeat-update）}$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
