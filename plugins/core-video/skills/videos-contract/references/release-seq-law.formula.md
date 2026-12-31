---
persona: fos
---

# ReleaseSerialLaw（準發布影片序號；videos-contract SSOT）

> 本檔只定序號欄名、連號與分流；檔名格式與扁平版面 SSOT＝`title-name-law.formula.md`（UniformDriveName）。原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝ReleaseSerialLaw）。

$$\text{ReleaseSerialLaw}:\;serial=\texttt{\%03d}；\;lane=channel\times kind；\;\forall lane:\;serial\in\{001,\dots,n\}\;\text{連號無洞、不重號、不混數}$$

- **準發布**＝主檔 frontmatter 有 `serial: "NNN"`（字串、3 位）；**沒有 `serial`＝尚未配序號**（≠ 實驗測試，頻道看帳本），不寫序號。欄名只用 `serial`，不另開 `release_seq`／`release_kind`；種類沿用主檔 `type`（`story`／`lecture`）與帳本 `channel`。帳本 `slate.serial` 是同一數字的鏡像，須與主檔 `serial` 一致；取名由 `video_title.py`／`drive_name_for(slug)` 負責，本檔只定欄名與連號規則。
- **lane**：頻道（ai-brain／mind-science／使用者層頻道）×種類（故事／教學／短片）。例：AI 大腦故事、AI 大腦教學、心靈科學故事、心靈科學教學各自 001 起。
- **排序**：發片帳本 `slate.release_seq` 既定發片序 ≻ 主檔 `created`；新片進 lane 取下一號（尾端 +1）。排序有洞（例如先規劃了未製作的 idea）時，**序號以實際成片依序壓成連號**，不留洞；後補進前面的片須整 lane 重排並同步改 Drive 檔名（`drive_rename.py`，同 file id 就地改名）。
- **下一部（ReleaseNextLaw）**：$next\vert 第幾部\vert 片尾預告=$ `video_slate.py next`（`--after SLUG`＝本片之後那部）；`order`＝排序建議。
- **排程照發片序（ReleaseOrderLaw）**：同 lane 長片 $release\_seq_a<release\_seq_b\Rightarrow publishAt_a<publishAt_b$。前面的片沒公開也沒排在更早 → 後面的不准排；前面的片暫緩、捨棄或 `publish_hold` 不算。短片（看 slug，不看帳本 `format`）、實驗片、無 `release_seq` 不適用。閘＝`video-publish` `yt_schedule.order_blocks`（exit 79）；`publish_on` 已過卻沒有 YouTube 連結＝沒發成，不算公開。使用者明令才在 `upload`／`release` 加 `--out-of-order 理由 --by {turn}`，逐筆記 `publish/order-override.ndjson`。
- **頻道首部片**。可在 `youtube-publish.yaml` 的 `channels.{頻道}.first_video` 填帳本的長片 `video` slug，應填該系列發片序最前的一部（填後面的，前面幾部會一直等它、它又被前面擋住）。同頻道其他長片跨片種都等首部片公開才能排程，含未編發片序的片。首部片已排程或同批排程時繼續等。設定指向查無此片時擋下並回報設定錯誤。判定由 `video_slate_order.first_video_block` 共用，`video_slate.py next` 與看板顯示「等〈片名〉公開」。
- **分流**（Drive 根目錄見個人設定 `drive-folders.json`）：頻道正片（有無序號皆同）依帳本頻道 → `1 - AI 大腦頻道`／`2 - 心靈科學頻道` 下依種類；**使用者本人**照片影片 → 使用者層登記的個人頻道（`serial_name: false` 者不給 `serial`）；真樣片、他人照片影片或他人臉為主（`face_owner=other`）→ `0 - 實驗測試`。
- **Drive 只放壓縮版**（壓縮標記、編碼字樣、版號不寫進檔名）；**KC `videos/{channel}/resources/{slug}/out/` 留原始檔**（本機工作檔名保留 slug＋版號，見 TitleNameLaw LocalSafeLaw）。
