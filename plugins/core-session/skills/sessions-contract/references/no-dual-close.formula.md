---
title: "NoDualCloseLaw（ScrollLaw 附則）"
persona: fos
created: 2026-11-16
source: ".ai-core/tasks/260101-demo-3d955a/references/i17-scroll-single-engine_truth-synthesis.md §⑦"
---

# NoDualCloseLaw（不得以雙引擎並行收尾）

$$\text{NoDualCloseLaw（ScrollLaw 附則）}=\forall\,\text{替換}(old\to new):\;\text{交付}\Rightarrow\big(\text{old 已刪}\;\vee\;\text{retire\_by}(old)\le 14\text{ 天}\wedge\text{owner}\neq\varnothing\big)；\;\neg(\text{dual}\vee\text{shadow}\vee\text{fallback}\to old)\;\text{作為完成狀態}$$
$$\text{並存期}：\text{新機制可用}\neq\text{完成}\;\wedge\;\text{舊路徑刪除}=\text{完成}；\text{並存}\Rightarrow\text{開關暫存}\wedge\texttt{`dual_lint.WHITELIST`}\ni(\texttt{`retire_by`},\texttt{`owner`}（卡）)；\text{影子比對}\in\text{離線 replay}，\text{影子}\in\text{現場重排}=\text{並存}；\text{讀取失敗}\Rightarrow\text{fail-closed}（\text{拒絕動作}\wedge\text{保留現狀}\wedge\neg\text{退回舊路徑}；\texttt{`scroll_visible.EngineUnreadable`}）$$
$$\text{共用事實}：f\in\text{新}\cap\text{舊}\Rightarrow f\in\texttt{`scroll_facts`}（\text{唯一來源}=\text{frontmatter}\;\texttt{`created`}，\text{mtime}\notin\text{來源}）\wedge\text{新路徑}\not\to\text{退場函式}；\text{封存}\in\{\text{資料},\text{文件}\}；\text{程式碼狀態}\in\{\text{執行路徑上},\text{已刪除}\}$$
$$\text{機械閘}：\texttt{`scripts/dual_lint.py`}\{L1\text{ 開關到期},L2\text{ fail-open 回舊},L3\text{ 退場模組被 import},L4\text{ 休眠承諾}>21\text{ 天},L5\text{ 影子在現場},L6\text{ 可見性事實讀 mtime}\}+\texttt{`tests/test_scroll_invariants.py`}(U1–U12)\xrightarrow{\texttt{`scripts/scroll_gate.py`}}\big(\text{KC pre-commit}[\texttt{`scripts/hooks/pre-commit-scroll.sh`}；\text{安裝}=\texttt{`scripts/hooks/install-scroll-hook.sh`}]\cup\text{formula-os-release ExitGate}\big)；\text{寫盤口執行期閘}=\texttt{`scroll_surge`}[\text{SurgeGuard},\text{EditKeep},\text{KeepEdit}]\text{ 於 }\texttt{`_land`}；\text{新寫盤路徑}\Rightarrow\texttt{`_land`}，\text{另開換檔點}=\varnothing$$
$$\text{KeepEdit（單一機械不變式）}：\forall\,\text{行}\in(\text{現檔}\setminus W)\Rightarrow\text{行}\in\text{新版本}\;\text{（已存檔未送的字）}，W=\text{機器最後寫出全文}\;(\texttt{`.SCROLL.md.written.json`}\text{ 的 text 欄}，\texttt{`_mark_written`}\text{ 自記}，\texttt{`scroll_machine.py`}\text{ 讀})；\text{判定不經單位分類（}\texttt{`edited_units`},\texttt{`classify`},\texttt{`alias`}\text{ 判錯不再放行）}，\texttt{`--force`}\not\Rightarrow\text{放行}；\text{字離開}\iff\text{送出}(\texttt{`user_send`},\texttt{`cut`})\vee\text{你的動作}(\texttt{`sent`},\texttt{`deleted`},\texttt{`hidden_user`},\texttt{`snoozed`})$$
