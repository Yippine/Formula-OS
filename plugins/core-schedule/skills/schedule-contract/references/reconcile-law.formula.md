# ReconcileLaw（補跑對帳器）完整公式

> 調研來源：`.ai-core/tasks/260101-demo-584966/agents/i05-i07-catchup-research.md` §i05（anacron、K8s 控制器、Google SRE 內化）。

## 一句話

$$\text{Reconcile} = \{W_{session},\,W_{pulse},\,W_{win}\}\to\text{單一實例鎖}\to\forall e:\,due(e)\to\text{全機鎖空閒}\wedge\text{格子沒人佔}\to\text{補一支}\to\text{記帳}$$

$$due(e)=\underbrace{prev\_fire(e)>last\_success(e)}_{\text{該跑沒跑}}\;\wedge\;\underbrace{now-prev\_fire\le catch\_up\_window}_{\text{補試時間範圍內}}\;\wedge\;\underbrace{\forall b\in blocked\_by:\,b\text{ 本週期已成功}}_{\text{前者做完}}\;\wedge\;catch\_up=true\;\wedge\;idempotent\;\wedge\;status=active$$

$$\text{每次叫醒}\le 1\text{ 支}；\;\text{同 }slug{+}prev\_fire\text{ 只試一次（失敗也不重試，等下一週期）}；\;\text{預設 dry-run，}\texttt{--apply}\text{ 才執行}$$

## 欄位

| 欄位 | 意思 |
|---|---|
| `trigger.catch_up: true｜false` | 錯過要不要補。`false` 永遠不補（例：彈窗確認的下班模式） |
| `catch_up_window: "4h"` | 補試時間範圍：應觸發時刻後多久內還值得補。create 未給時依體量預設 L 4h／M 6h／H 12h |
| `ledger: {path, match}` | 「真的跑了」的證據；沒有就看 OS 上次成功時間 |
| `wake_source: true` | 只負責叫醒對帳器的條目，不佔格、不被補 |

$$\text{證據優先序}：`ledger`\text{ regex}\succ\text{對帳器帳本}\succ\text{OS 實況（Windows LastRunTime＋結果 0；systemd }`ExecMainExitTimestamp`+`Result=success`\text{）}；\;\text{相對間隔（}`every`\text{）以「上次＋間隔」當應觸發時刻}$$

## 跑法（跨環境）

$$\text{run\_now}(e)=\begin{cases}\texttt{systemctl --user start} & systemd\text{-}user\\ \texttt{schtasks /Run}（\text{ACL 擋時以同一使用者直接跑 command，不提權}） & windows\text{-}task\\ \text{sudo\_needed}（\text{只記帳}） & systemd\text{-}system\\ \texttt{bash -c command} & crontab\end{cases}$$

$$\text{環境不符（沒有 systemd、不是 WSL、單元不存在）}\to`env_unavailable`\text{，只記帳不炸}$$

## 叫醒來源（都只是叫醒，彼此不協調也不會重跑）

| 來源 | 安裝方式 | 降級 |
|---|---|---|
| SessionStart hook | core-foundation 的 h13 背景呼叫，30 分鐘節流（`AICORE_DISABLE_RECONCILE=1` 關閉） | 缺 core-schedule 包即略過 |
| 每小時 pulse | `schedule.py wake-setup --apply`：systemd user timer `aicore-reconcile` | 無 systemd 改 crontab；都沒有只靠 hook |
| Windows 喚醒／登入／解鎖 | wake-setup 印出管理員 PowerShell，手動貼一次（工作名 `AI Core Reconcile`） | 非 WSL 略過 |

$$\text{launcher}=`${XDG_STATE_HOME:-~/.local/state}/ai-core-schedule-os/reconcile-wake.sh`\text{；外掛升版後由下一次 SessionStart 叫醒的新版腳本改寫路徑}；\;\text{帳本同目錄 }`reconcile.jsonl`$$

## 跳過原因（`reconcile_skip`；同原因同週期只記一筆）

| reason | 意思 | 之後 |
|---|---|---|
| `window` | 超過補試時間範圍 | 放棄本次，等下次排程 |
| `not_idempotent` | 重跑不安全 | 放棄 |
| `no_evidence` | 沒有帳本也查不到 OS 紀錄，無從判斷 | 補 `ledger` |
| `sudo_needed`／`env_unavailable`／`unsupported` | 當前環境不能跑 | 放棄 |
| `blocked` | 前者本週期還沒成功 | 下次叫醒重算 |
| `slot_busy`／`lock_busy` | 格子被佔／全機鎖忙 | 下次叫醒重算 |
