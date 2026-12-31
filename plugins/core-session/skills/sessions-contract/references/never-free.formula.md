---
title: "NeverFree：永不可免問清單（AutoDecide 單一 SSOT）"
created: 2026-11-05
source: "260101-demo-6776bf i04 綜述＋使用者裁定"
consumers: ["scripts/decision_ledger.py（mine／classify-class 讀下方 json 區塊）", "scripts/session_views.py autodecide_rewrite（turn_write P3：命中即不改寫為自決）", "sessions-contract SKILL.md §二十 AutoDecideLaw", "session-next/references/self-improve.formula.md Tier L2"]
---

# NeverFree：永不可免問清單

$$\text{NeverFree}(d) \Leftarrow \exists\,c \in \{\text{NF1..NF7}\}: \text{match}(c,\,d.\text{question}\oplus d.\text{rec}) \vee d.\text{tag}=\#value；\;\text{NeverFree}(d) \to \text{恆問使用者（顯式 y／accept）}，\text{不入 Tier 1 提名、不得被 AutoDecide 改寫為自決}$$

$$\text{優先序}: \text{NeverFree} \succ \text{Tier 0} \succ \text{Tier 1（統計提名＋使用者一次 y）} \succ \text{Ask}；\;\text{NfExempt}：\text{Tier 0 規則顯式標}\;\texttt{nf\_exempt:[NF\_i]}\;\text{（註冊表 activate 列，須附使用者裁決來源）才越過所標類別，所中 NF 類}\subseteq nf\_exempt\;\text{方可自決；未標一律問}；\;\text{現行唯一：A0-02 FOS 發布時機}\to[\text{NF2},\text{NF3}];（比對式只認「發布＋時機／何時／現在／等」句型）$$

$$\text{防自我擴權}: \text{本檔與}\;\texttt{\textasciitilde/.ai-core/personas/\{user\}/ledgers/autodecide.ndjson}\;（\{user\}=\text{使用者人格，由 }\texttt{persona\_paths.config\_path}\text{ 解析}）\;\text{之修改}\subset \text{NF3（FOS 內容變更）}；\;\text{判定偏保守：關鍵字誤中只會多問一次，漏中才會替使用者做錯事}$$

$$\text{NF 類（永不免問）}：\begin{aligned}
&\text{NF1}：\text{不可逆（刪除、force push、filter-repo、無備份覆寫、正式庫）}；\because\;\text{推翻無法回滾，事後列帳失去意義} \\
&\text{NF2}：\text{對外可見（push 遠端、發布、公開／分享、發信、上傳、工作用 Drive／公司工作區、交付他人）}；\because\;\text{他人已看到即不可撤回} \\
&\text{NF3}：\text{FOS 內容變更（skill／hook／contract／規則／CLAUDE.md／settings／plugin；含 session 機制（卷軸、討論／開發端、門鈴、交接包、plain）與本檔、註冊表）}；\because\;\text{影響所有 repo 與 AI 自身治理；SkillChangeConsentLaw 只認顯式 y} \\
&\text{NF4}：\text{金鑰／權限／費用（token、密碼、sudo／管理員、付費 API、訂閱、授權）}；\because\;\text{SecretHygiene 與預算為一級決策軸} \\
&\text{NF5}：\text{涉及他人（主管、同事、客戶、主管、他人行事曆）}；\because\;\text{代表他人表態} \\
&\text{NF6}：\text{價值／審美／個人敘事（#value、命理說法、影片人設、文案語氣）}；\because\;\text{D012.2：暫不設免問閘，只有使用者知道答案} \\
&\text{NF7}：\text{與既有裁決衝突（推翻、矛盾）}；\because\;\text{照較晚原話，衝突本身要使用者知道}
\end{aligned}$$

$$\text{機器判定}：\text{`decision_ledger.py`}\text{ 讀下方區塊；改 pattern 即改 NeverFree，屬 NF3}$$

```json
{
  "NF1": {"name": "不可逆", "pattern": "刪除|刪掉|刪|清除|清空|移除|丟棄|force|filter-repo|reset --hard|覆寫|不可逆|無法復原|正式庫|正式機|prod\\b|production|drop table"},
  "NF2": {"name": "對外可見", "pattern": "push|推送|推到|推上|發布|發佈|release|公開|上架|分享|寄出|寄給|發信|email|Gmail|上傳|工作區|公司|交付|對外|遠端"},
  "NF3": {"name": "FOS 內容變更", "pattern": "skill|hook|contract|契約|SKILL\\.md|CLAUDE\\.md|settings|plugin|外掛|FOS|formula-os|律|Law\\b|規則|trigger-map|output-?style|autodecide|never-free|卷軸|討論端|開發端|門鈴|交接包|plain|turn 模板|/session-|session-[a-z]+|/[a-z]+-[a-z]+"},
  "NF4": {"name": "金鑰／權限／費用", "pattern": "金鑰|token|密碼|password|secret|憑證|權限|sudo|管理員|admin|付費|訂閱|費用|價格|NT\\$|額度|授權|license"},
  "NF5": {"name": "涉及他人", "pattern": "主管|同事|客戶|主管|老闆|他人|對方|老師|家人|朋友|行事曆"},
  "NF6": {"name": "價值／審美", "pattern": "命理|命相|八字|紫微|面相|手相|手面相|命盤|大運|流年|天干|地支|五行|十神|相沖|高關聯|人設|語氣|文案|審美|風格|配色|視覺|片頭|配樂|旁白|口吻|敘事|頻道", "tags": ["value"]},
  "NF7": {"name": "與既有裁決衝突", "pattern": "推翻|矛盾|與既有裁決|與.{0,8}已裁.{0,4}衝突"}
}
```
