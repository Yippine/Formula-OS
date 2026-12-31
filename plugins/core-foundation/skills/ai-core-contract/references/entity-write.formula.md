---
persona: fos
source_skill: ai-core-contract
---
# 多宿主實體主檔寫入

## 定義

本流程適用於具 YAML 檔頭的 UTF-8 單一實體主檔。沿用各技能的路徑、模板、狀態與驗收條件。帳本、TASKLIST、ACS 回合、目錄樹、二進位附件及技能本身各走專用腳本。

## 規則

- Claude、Codex、agy 共用同一份正式實體。工作樹缺帳時回查正式目錄，三家只寫該份主檔。
- 新增、替換與移動由腳本解析宿主及對話編號並落檔。缺身分、檔頭無效、同名或原稿過期時停止，保留草稿及原檔，回報原因。
- `writer_host`、`writer_session`、`writer_at`（含時區）記錄最後一次成功寫入。保留原作者、人格、建立日期與來源。替換內容相同時略過，不改署名。

## 架構

同一次 Bash 呼叫先以 XpkgSh v1 定位。宿主沒有展開 `CLAUDE_SKILL_DIR` 時，代入呼叫技能的實際目錄。`$E` 是共用寫入器。每次操作分配私有暫存目錄，`$base` 是編輯前逐位元組複製且保留不變的獨立副本，`$draft` 是依模板備妥的完整新稿，包含檔頭與正文。

```bash
xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }
E=$(xpkg ai-core-contract scripts/entity_fm.py) || exit 3
work=$(mktemp -d "${TMPDIR:-/tmp}/aicore-entity-XXXXXXXX") || exit 1
base="$work/base.md"
draft="$work/draft.md"
```

## 流程

1. `$path` 是主檔路徑。新增時只備妥草稿。其餘操作先執行 `cp -- "$path" "$base" && cp -- "$base" "$draft"`，成功後只編輯草稿。保留舊欄位、正文與其他人的改動。
2. 依操作選下列一行。拿掉 `--apply` 可預覽差異，敏感內容勿輸出到紀錄。

| 操作 | 命令 |
|---|---|
| 新增 | `python3 "$E" create "$path" --input "$draft" --apply` |
| 更新、連結、解除連結 | `python3 "$E" replace "$path" --base "$base" --input "$draft" --apply` |
| 移動或封存並更新欄位 | `python3 "$E" move "$path" --to "$target" --base "$base" --input "$draft" --apply` |
| 紀錄檔追加一行 | `python3 "$E" log "$log" "訊息" --apply` |
| 原文移動並更新署名 | `python3 "$E" move "$path" --to "$target" --base "$base" --apply` |

3. 連結欄位以穩定識別碼或正規化路徑比對，依原順序只追加缺少的目標，解除時只移除匹配項。雙向連結逐檔合併、替換並回讀兩端。若第二端失敗，記錄已寫端及缺口。過期時從最新副本重建草稿，僅重套本次差異。
4. 移動時 `$target` 是同一檔案系統內、父目錄已存在且尚無檔案的新路徑。依該技能規定設定封存狀態、日期及路徑。腳本依路徑排序取得雙鎖，以硬連結發布完整新檔，重新核對來源後才移除舊檔。拒絕符號連結、目錄、跨裝置與撞名。兩個路徑的變化不具單一交易性，若程序意外中斷而兩份並存，先核對內容和署名再恢復，勿逕刪。
   `log` 只收 `.log` 檔與單行訊息，自動補時間、宿主與對話編號，並行追加不互蓋。先寫成主檔再追加紀錄；主檔失敗就不寫紀錄。
5. 回讀確認內容與署名，完成該技能要求的索引、反向連結及配對資源同步，才清理自己的暫存檔。多檔中途失敗須明列已成功與尚未完成部分。
