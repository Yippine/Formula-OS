#!/usr/bin/env python3
"""scroll_hub.py — 中心聚合卷軸（I25；r02 §4.2 SortOnClean／§4.4 Preserve／§4.6 HubTriage／§4.7 HubVerbatim／§五 接管）

中心本身也是 ACS：卷軸＝`.ai-core/sessions/{中心 ACS}/SCROLL.{md,json}`（不加前後綴，同一套 scroll.py）。
本檔只做「把被接管子卡的 SCROLL.json 未清單位聚合進中心卷軸」＋「中心 /session-reply 送出時把子卡單位轉回子 ACS」。

  聚合（hub）  依該中心卡片檔卡序，逐張被接管的卡（sv.card_takeover＝PP.takeover_value，與 sv.taken_by 同一規則）讀其子 ACS SCROLL.json.entries（＝未送出單位；
              送出即清空，所以 entries 全部就是未清），複製單位描述（uid／path／item／group…，不搬檔、不改子卷軸），
              本文渲染時仍讀子 ACS 原檔（HubVerbatim：逐字，不轉譯、不補述），前面只加一行中心註記（卡名｜子卷軸｜區）。
  版面        （261030 雙中心 Feed 流 140 改欄）頂「各卡最新進度」表格
              （欄位 SSOT＝hub_layout.toc_cols；主線層級優先、同層 Priority 高→低，各卡區同序；Card＝session cards 卡名，中心自己＝中心卡名（中心端））
              → 中心自己一區 → 依卡序各卡一區（不加卡區首行；區內最新 turn 在最上）→ 底「預設採用清單」；
              單位標頭＝一行連結（scroll.header_line LinkHead：`[{uid}](相對路徑#L行)`；中心轉寫的 plain 顯示來源／被委派 ACS 的 uid＝SrcUid，
              只有中心自己建立的 plain 用中心 uid；不加任何短名／前綴），
              本文＝plain 原文，不再逐單位加 📇 狀態行
  去重        中心自己的回報副本（writer-callback，子卡已接管且有子卷軸）不成單位（sync 不收、重彙整移除）；
              中心自己 plain／T1 單位只剩「看 X turn N（路徑）」對照行 → 不成單位；你改過未送的單位一律保留
  已讀判定    （261029 D105.2=y，子卡討論端常被門鈴自動開窗，
              開窗≠使用者看過，會把未看的 plain 誤判已裁丟掉）被接管卡的子 SCROLL.json.entries 全收；移出只認三種證據：
              中心送出過（route 清子卷軸）｜使用者回過（ReplyRef：中心回覆檔貼過該 turn 路徑）｜已裁（子卷軸 sync 的 DecidedOut）
  SeenDrop／SupersedeOut 回溯身分看過的子卡單位（含轉寫副本 alias）＋同卡已送到 turn N 且送出前就在的 ≤N 未改單位
              → 中心不再出現，子卷軸也清（不再殘留、合併或重排卡窗後重推）
  自動彙整    （261029 D105.1=y）子卡卷軸 sync 後 → `hub-refresh {子 ACS}`（h3 收工背景觸發）重彙整接管它的中心；
              中心兩端進場（develop-enter／discuss-enter）也彙整一次；不再只靠手動 `hub`
  你指定`hub {中心} --add {acs}[/turn[/item]]｜{acs}/250-260` 把不在中心的 ACS／turn 列入（不受重撈標準與卡窗限制）：
              子卷軸有的單位直接收；指定 turn 範圍內子卷軸沒有的 plain 依原檔 item 補成單位；ACS 屬某卡 → 依卡序放，否則接尾；
              節首標「你指定」。送出後記 manual_done 不再收回；展開滿 1 小時自動回一般排序（ExpandTTL，261109）；`--drop {同選擇器}` 提前取消
  LineCap     （261105 I37，使用者：中心卷軸不可以超過 5000 行；取代 D316.1 卡窗「前 10 張＋80 KB」與 HeaderOnly 只留標頭）
              全卷 ≤ 5000 行（AI_CORE_HUB_MAX_LINES 只能調低；重排時另留 APPEND_RESERVE 行給下次重排前新到的單位接尾，I40）。預算分配 budget()：你改過未送／等答／待批恆留 → 你指定（新指定先；含中心自己的 turn；NamedFirst 261106 I39：放不下也強制收、已送出／已裁也重新列回＝ReopenLaw，expand 回 line 說明每個點名的去向）
              → 新到（1 小時冷卻期內置頂，AI_CORE_HUB_FRESH_TTL_S）→ 其餘；其餘依卡序加權輪流（每輪每卡 1＋分數÷25 個 turn，卡內新→舊，放不下的跳過＝水位填充），
              版面＝ThreeTier（261109 D5.1，261123 重申；取代 SingleOrder 的新到置頂與 AskFirst）：護欄你點名 → 你改過未送置頂；其餘＝卡優先序 → 同卡 turn 新到舊 → item 原序（新到只影響預算收錄、不置頂）；
              卡多就每卡分得少、內容少就自動放寬（動態演變，personal／work 同一套）。
              StaleOut（261109）：超過 24 小時且同卡已有更新 turn／卡已結案／不在卷軸上的舊單位不上卷軸（omit=stale，可展開；發布閘 hub_stale_gate.py）。預算外單位 omit：標頭與內容都不畫；
              版首目錄「未顯示」欄列每卡省略的 turn／item 數（expand＝hub --add，展開者最優先、仍守上限）。
              機械閘：scroll.compose／flush／tail 寫中心卷軸時再驗一次行數，超過就從尾端省略（你的字、待批、目錄不省略）
  SortOnClean （`hub --resort` 你改過也重排：改過未送的單位與總回覆原文保留、只移位；改版重產用）中心 SCROLL.md 未被使用者動過（sha＝machine_sha，或無檔）→ 依卡序全量重排（改過未送的單位原文原位保留＝Preserve）；
              動過 → 不重排，只把新單位接尾（scroll.flush，AppendLaw）；擴充編輯中 → 延後
  回覆路由    中心 consume 送出的子卡單位 → 依 uid 的 acs 段分組，各寫一則 writer turn 到該子 ACS（登 INBOX），
              並自子卷軸清掉對應單位（同 SentOut；子卷軸上改了未送的單位 Preserve 不清）；中心自己的 writer turn 只留對照行
  FocusLaw`scroll focus {中心} {acs…} --apply` 設「只看這些卡」
              （值存 hubs/{中心}.json scroll.focus，sv.scroll_pref 讀）：子卡單位只收名單內 ACS（scroll_visible.unit_fate 判 R4:focus，只藏不刪）；
              中心自己的單位不受名單裁切；你改過未送／等答／已答待閱恆留；`--clear` 取消即回來（子卷軸不動）
欄位（中心 SCROLL.json）：
  entry.hub＝{card, repo, zone∈{y,normal}, src_seq, scroll（子 SCROLL.md repo 根相對）}（只子卡單位有）
  entry.hub_lead＝區首標題（重排時設在各區第一個單位）；entry.hub_trail＝底區文字（重排時設在最後一個單位）
  data.hub＝{name, cards[{card, repo, acs, units}], default_adopted[], routed_pending{acs: [uid]}, updated}
"""
import argparse
import contextlib
import hashlib
import datetime
import json
import os
import re
import unicodedata
import time
from pathlib import Path

import scroll as sc  # noqa: E402,F401
import scroll_store as _store  # noqa: E402,F401
import session_views as sv  # noqa: E402,F401

# I44 P4 門面：函式本體在下列模組（依相依序），本檔保留同名綁定；對本模組屬性的指派同步到定義模組（scroll_facade）
import scroll_facade as _facade  # noqa: E402
import hub_collect  # noqa: E402
import hub_layout  # noqa: E402
import hub_seen  # noqa: E402
import hub_once  # noqa: E402
import hub_body  # noqa: E402
import hub_send_route  # noqa: E402

_facade.install(__name__, [hub_collect, hub_layout, hub_seen, hub_once, hub_body, hub_send_route])
