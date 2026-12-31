# session-next SelfImprove（三級制）

> SSOT＝本檔；session-next Step 2.5 StrongRef。判準源：conscience-contract §五（leaf update→execute／Layer 0→halt）＋self-management 頻次律（門檻只信機械訊號）。

## 一、Harvest（候選來源，只讀本 CCS 期間）

$$\text{Harvest} = \underbrace{\text{T3 原話段}\cap\text{糾正語}}_{\text{高}} \cup \underbrace{\texttt{decision\_ledger}\;reject\mid modify\mid clarify}_{\text{中：回推產生該 rec 的規則}} \cup \underbrace{\texttt{gap\_ledger due --threshold 3}}_{\text{中：機械}} \cup \underbrace{\text{AI 自評「本次值得迭代」}}_{\text{低：上限 L1}}$$

- 糾正語（初稿詞表，待 decision_ledger 回測校準）：「不對」「不要再」「請注意」「應該是」「看不懂」「你理解錯誤」「又」「說過」。
- **SentinelPump**（讓手動自我改善自己跑）：`python3 "$H/gap_ledger.py" unlabeled --limit 500 --json` 筆數 ≥ 10 → 派 `agent-role-sentinel` [sub, sonnet, 背景] 歸類；不等它回來，下一次收尾消費其 `due`。
- 證據鍵 `{目標 skill}:{問題類型}`；每筆寫 `gap_ledger.py add --kind update --key {鍵} --evidence {turn 路徑或 D-ID} --source session-next`（共用 capability-gaps.jsonl，不另開帳本）。

## 二、Tier

$$\text{Tier}(c)=\begin{cases}
L2\;(\text{human gate}) & \Leftarrow target.layer=0 \vee target\in\{\text{CLAUDE.md, hooks, settings}\} \vee \text{對外可見（release/push/send）} \vee \text{刪除／封存} \vee \text{Gate 放寬或涉 SecretHygiene}\\
L1\;(\text{你一次 y}) & \Leftarrow \neg L2 \wedge (\text{流程步驟／旗標／預設值} \vee \text{scripts} \vee \text{跨}>1\text{ skill} \vee \text{description} \vee \text{新建 skill} \vee \text{證據}<2 \vee \text{來源僅 AI 自評})\\
L0\;(\text{自動套用}) & \Leftarrow \neg L2 \wedge \neg L1 \wedge \text{只動措辭／範例／模板／FORBIDDEN 補一行} \wedge \Delta\le 15\text{ 行} \wedge \texttt{gap\_ledger}\;\text{同鍵}\ge 2
\end{cases}$$

$$\text{L2 判準}\supseteq\text{NeverFree（SSOT＝}\texttt{sessions-contract/references/never-free.formula.md}\text{，兩處不一致時以該檔為準）}$$

## 三、Apply

$$L0 \to [sub,\;sonnet]\;\text{依 skill-update 套用} \to \text{MachineGate} \to \begin{cases}\text{全過} & \to \text{單獨 commit 進 dev}\;\texttt{update(auto): \{skill\} …}\;（\text{可 revert；不 release、不 push}） \\ \text{任一不過} & \to \text{revert 該檔，降 L1}\end{cases}$$

$$\text{MachineGate} = \text{skill-audit 無新增 ❌}（\text{I11 分數輸出落地前之代替}）\wedge \text{該 skill scripts/tests 全綠（有才跑）} \wedge \text{行數／DescCharLimit 不超}；\;\text{Opus 只看 diff＋閘結果}$$

$$L1 \to \text{T1 列表等你一次 y（只認顯式 y；沉默≠同意，未回維持 ⏸ 下輪續列，SkillChangeConsentLaw）}；\;L2 \to \text{不在收尾改}，\texttt{session-send}\;\text{到契約主責 ACS 並開 TASKLIST item}$$

$$\text{結算}: \text{套用／你 y 後}\;\texttt{gap\_ledger.py settle --key \{鍵\} --verdict created}；\;\text{你拒}\to rejected；\;\text{暫緩}\to deferred$$

## 四、T1 終輪 Candidates 表（取代舊三類清單；列數＝候選數，不得合併）

```
⊢ Candidates（{n} 項；sentinel 未歸類 {u}）
| id | 來源 | 訊號 | 目標 skill（layer） | 改動 | 級 | 證據 | 狀態 |
| C1 | turns/{nnn}-writer-main.md L3 | 糾正 | text-to-plain（5） | T2 渲染規則補一行 | L0 | 2 | ✅ {commit} |
| C2 | gap_ledger ×3 | 重工 | session-send（5） | --each-seg 旗標 | L1 | 3 | ⏸ 待你 y |
| C3 | D133.2=reject | 推薦未命中 | sessions-contract（0） | ReplyTemplateLaw | L2 | 1 | 📌 已送 human gate |
```

無候選 → 一行 `⊢ Candidates 0（sentinel 未歸類 {u}）`。

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
