# Flag Registry（單字母旗標全域律 SSOT）

> 被引用者：skills-contract Law 20（FlagRegistryLaw）、skill-create、skill-audit。

## 保留字母表

| 字母 | 長名 | 意思 | 適用 |
|---|---|---|---|
| `-t` | `--task {slug}` | 容器＝task | 所有「放哪／掃哪」的 skill |
| `-p` | `--project {slug}` | 容器＝project | 同上 |
| `-n` | `--domain {d}` | 容器＝notes 的某個 domain（n＝notes；長名沿用 `--domain`） | 同上 |

## 規則 R1–R4

$$\text{R1 保留}: \{-t,-p,-s,-n\}\;\text{全域唯一語意}；\;\text{R2 長名必有}: \forall\;\text{短旗標}\;\exists\;\text{長名}；\;\text{R3 其他概念}\to\text{只用長名}；\;\text{R4 機械閘}: \text{skill-audit 掃 argument-hint，保留字母異義}\Rightarrow\text{FAIL}$$

## 例外清單（Exception List）

| 項目 | 狀態 | 理由 |
|---|---|---|
| `task-run -s`＝`--skill` | **登記例外，定案不改**（N2） | task-run 的對象是 role／skill，不是 notes／references 容器，執行時不混淆；高頻指令，改字母成本最高 |
| `entities-overview +t/-t`、`+s/-s` | 非旗標，不受 R1 規範 | 這是「加減號運算子」（新增／移除），不是命令列旗標 |

## 調研依據（Rationale）

- GNU Coding Standards 維護共用長選項對照表，同一長名在所有程式對應同一短字母：https://www.gnu.org/prep/standards/html_node/Option-Table.html
- clig.dev 主張短字母稀缺、只給最常用者，同一件事在各子指令用同一旗標：https://clig.dev/
- Cobra（kubectl／gh 框架）對同一字母重覆定義直接報錯，是機械檢查而非風格建議：https://cobra.dev/docs/how-to-guides/working-with-flags/
- kubectl／gh 把少數字母保留為全域範圍選擇器（如 `-n` namespace），在每個子指令意思都一樣；git 的 `-n` 在 add/push 是 dry-run、在 commit 卻是 no-verify，是公認的反面教材，本表正是為避免重蹈覆轍而定案。

## 已退場字母

| 字母 | 原義 | 退場 | 理由 |
|---|---|---|---|
| `-s` | `--schedule {period}`（容器＝排程期間實體） | 已退場 | 排程期間實體併入 parent task，`-s` 容器旗標隨之退場；現存 `.ai-core/schedule/` 是本機 OS 排程登記簿，不是筆記容器。`-s` 目前只剩 `task-run -s`＝`--skill` 登記例外 |
