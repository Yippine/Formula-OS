#!/usr/bin/env python3
"""scroll.py — ACS 卷軸（SCROLL；r22 §1／§6，261025 D303.1=y；261027 r02 §四／§五 單位化＋累積制＋Preserve＋taken_by，D218.1=y；261028 D389.1／D389.2 ReplyRef＋DecidedOut＋AckUpto）

卷軸＝討論端／solo 端要給使用者看的檔（已回覆＋已回報＋plain，扣掉已推播／已投遞），
切成「單位」攤成一份排版好的長文，使用者直接在上面回覆，/session-reply 收走（可 {acs} 389Q1／389-401 只送點名單位）。

檔案（ACS 目錄根）：
  SCROLL.json  正本（機器專用、原子寫）：{version=2, acs, taken_by, seq, entries[], consumed_seq, machine_sha, seen_upto, edited,
               pending_y[], sync{floor, seen[], refs[]}, last_consume}
               entry（＝單位）＝{seq, uid, item, group∈{已回覆,已回報,plain,待批}, path（repo 根相對）, acs, ts, sha（原檔）,
                       body_sha（渲染本文＝machine_sha）, rendered, id?／note?（待批）}
               consumed_seq＝已送出單位的 seq 上限（消費指標；送出單位不留內容，正本＝寫出去的 writer turn）
  SCROLL.md    閱讀面（使用者可直接改）；每單位標頭 `{uid}` ｜ [`路徑`](可點連結#L行)＋該單位排版內容，單位間 ---
  SCROLL-edits.ndjson  Preserve 帳：{ts, id, event=edit, machine_sha, user_text}；只記「改了未送、被接尾／rebuild／
               consume 重寫碰到」的單位，同 id 同內容不重記；送出不記；送出時刪掉已送單位的舊紀錄，
               只留仍在卷軸上的單位（SentPrune，D255.1）
  SCROLL-writes.ndjson  WriteLog：{ts, event∈{write,conflict,deferred,ghost}, op, why?, seqs?,
               ids?, disk_age_s, editing}；每次寫盤／寫前比對衝突不覆蓋／編輯中延後／略過已送殘標頭各一行，衝突時直接看證據；
               超過 WRITES_MAX_B 只留後半
  檔名可參數化（ScrollName）：--name NAME｜AICORE_SCROLL_NAME → {NAME}.md／{NAME}.json／{NAME}-edits.ndjson／{NAME}-writes.ndjson（預設 SCROLL）
  .scroll.lock 檔案鎖（接尾／重產／收走互斥；§6 送出時討論端正在接尾 → 序列化）
  .scroll-editing  Cursor 擴充在 SCROLL.md 有未存內容時維持（≤120 秒未刷新視為過期）→ 腳本不寫磁碟，改由擴充於 buffer 內接尾；
               內容 {ts, pid, dirty}（擴充 0.3.5 起帶 dirty＝buffer 有未存的字；舊版無此欄視為 dirty）
  .scroll-save-req  SaveReq（261105 I38）：consume 讀檔前 dirty → 寫此檔請擴充先存檔，擴充存完刪檔（≤SAVE_WAIT_S 秒）→ 切點＝存檔那一刻

規則：
  UnitLaw     uid＝{acs}/{turn}/{item}；item＝plain 每塊編號（## Q{i}｜／## D{k}｜／## T{k}｜；舊式「要你決定」表＝D、
              「要你做」＝T；一句話與其餘無編號節＝S）；無任何編號 → 整檔一個單位 uid＝{acs}/{turn}（相容舊 plain）；
              待批＝{acs}/pending/{D…}；單位順序（同檔）＝S → 待裁 D → 要你做 T → 其餘 Q（r02 §4.3）
  AppendLaw   新單位恆接尾；寫前讀現檔，新檔＝現檔位元組＋尾段（腳本自驗 startswith，對既有位元組零改動）
  Preserve    任何改寫閱讀面的動作（接尾／rebuild／rebuild --only／consume 後重寫）先逐單位比對 body_sha：
              使用者改過的單位原文原位保留（只移位不改字）＋記 SCROLL-edits.ndjson；--discard {id} 才重產該單位（原改動仍在帳）
  ReplyEdge   缺檔／清空／全文刪除 → 依正本重產、回 result=missing（請使用者確認，不清正本）；
              部分單位刪除＝該單位已閱；整份未改 → 靜默同意；使用者最後存檔之後才接上的單位 → 未讀留在卷軸；
              標頭改壞 → 依單位序對回（以 --- 後首行對位），對不上 → 併入前一單位；首單位前文字＝總回覆；空卷軸 → result=empty
  UnchangedKeep（推翻 turn 414 Q1）未改（含 LayoutBlind 純排版差異）＝還沒看，留卷軸（unseen）；已閱只認標頭在＋本文清空、
              或只標 y／閱／已閱／可（ConsentMark；待批只認閱類）；整塊砍掉＝已閱（DeletedOut 261104；位置不限，DeleteSticks 261109；待批仍補回 restored）；點名（選擇器／PasteReply／PasteId）未改＝已閱
  SupersedeOut整份送出時同卡回到 turn N → 該卡 ≤N 未改單位＝看過一併清
  WriteGuard背景寫盤前 hold()：擴充標記或 QuietGuard（現檔≠machine_sha 且 QUIET_S 秒內存檔）→ 延後；
              write_md(base=讀到的現檔) 寫前再比對（CompareBeforeWrite）；parse 的 GhostGuard 略過已送單位的殘標頭（ghost[]）
  EditGate    （261106 I41，個人中心 19:43:10 事故：中心重排 hold() 通過後算了數十秒，期間你開始打字，寫盤撞「檔案較新」）
              write_md＝SCROLL.md 唯一寫入口，寫盤前一刻再看編輯標記：在 → 不寫、掛 md_conflict、記 deferred editing_at_write，
              呼叫端照衝突延後（WriteQueue／停手後擴充補寫）；consume 送出後清卷軸（user_send）只在 buffer 有未存的字時延後；
              AI 繞過 write_md 直寫 SCROLL.md 由 h18 ScrollWriteGate 擋
  StaleBase   （同事故；261109 DeleteSticks 精準化）殘標頭是機器上次落地時已拿掉的（不在 landed_ids）才算你存回舊 buffer →
              只補回你舊畫面上沒有的單位（landed_new）；其餘缺塊照算你刪的。寫盤沒落地的單位標 unlanded（不算你刪的）
  SendCut     （261105 I38）consume 切點＝讀檔那一刻的磁碟：讀前 SaveReq 請擴充存檔（buffer 的字算進來）；送出後 buffer 又 dirty
              （切點後又打字）→ 清空寫盤延後（md=deferred_editing，不撞編輯器「檔案較新」衝突，buffer 恆贏）；
              GhostSweep：md_conflict 在且不在編輯 → flush 先重寫掉殘標頭（切點後寫在已送單位下的字依 GhostRescue 移到最上，不丟不送）
  Accumulate  consume 只消費「有改的單位」與「已閱單位」，未改／未讀單位留在卷軸；
              選擇器只送指定單位，其餘一字不動：consume {acs} 389Q1｜389/Q1｜389Q1-389Q4｜389-401｜389Q3-391D1
              （無空格、含頭含尾；「389Q1 - 389Q4」空格、「389 到 401」「389 至 401」自然語言亦收；不用 ≤／≥；可多個，空白／逗號分隔）；
              turn 範圍＝turn 編號介於頭尾的全部單位；含 item＝依卷軸順序（同 turn 內 S→D→T→Q）頭單位到尾單位的連續段；
              acs＝單位所屬 ACS（中心卷軸聚合多 ACS：選擇器前置子 ACS id／slug token，或寫 {子acs}/389/Q1；不帶＝中心自己）；
              任一選擇器對不到 → no_match（列 unmatched＋units，整批不送）；consume --only 已廢除（用了只回遷移提示）；舊前綴 acs｜acs/turn｜acs/turn/item 亦收）；
              送出單位就清空：移出 SCROLL.md 與 SCROLL.json，不記流水、不留內容歷史（正本＝writer turn），只推進 consumed_seq
  MultiTurn   回覆過長 → 依單位切成多則 writer turn（seg i/n，同 session-send）；單節超長 → 依段落（空行、不切程式碼區塊）再切
  PendingY    FOS skill 待批項（T1 ⊢ 待裁 D… 且涉 skill／contract／hook／L1／L2）未見明確 y → 重列進卷軸；別的通道已裁 → DecidedOut
  ReportOrder plain 內引用的報告 *.plain.md（turns/ 以外）緊接該 plain 之後成節
  PasteReply對話框行首貼 `…/sessions/{acs}/turns/{n}-ai.plain.md`（沒下 /session-reply）＝/session-reply {acs} {n}：
              h7 偵測（discuss／solo 端）→ consume --paste {user turn}；走同一套選擇器，其餘文字＝點名單位的回覆（逐字置頂）；
              對不到的路徑略過，全對不到＝paste_no_unit 照一般對話。取代 ReplyRef 的被動清除（ReplyRef 維持關閉）
  AskMark     （261029 D414.1；取代中心 D134.1，不建 /session-ask、不加 --ask）提問只認「？」一種標記：卷軸單位內你加的任一行以「？」或「?」開頭，
              或貼 plain 路徑那行的前或後加「？」＝提問 → 該塊照常逐字送出（標「？提問」），但留在卷軸不清、不記已閱、不算待批 y；
              同一次 consume 混送（提問／回覆／已閱）；之後原樣再送＝仍在等答（不重送、不清），再改字＝重問或回覆，加「閱」／刪掉才清；「N 以下閱」口令不收提問塊
  FastClear中心卷軸送出＝先以你存的原文算送出計畫 → 回覆原文落 .scroll-outbox/（WAL，送完刪）→
              只剪已送單位（其餘位元組不動）立刻真寫盤（EarlyCut）→ 中心 writer；轉回子卡／響鈴／重排／prod 交背景 relay（scroll_relay.py，261113）；
              CutBase：OneWrite 批次基準取 SaveReq 存檔後的那份（舊取存檔前 → 送出必判衝突）；擴充不在中心 buffer 接尾（tail 回空）
  GhostHeal   正本已送、卷軸殘塊本文只含送出當下的字 → 你觸發的寫盤（送出／明說重排）前先剪；背景不剪（ReplyOnly）；切點後新字的殘塊留給 GhostRescue
  ReplyOnly   中心卷軸只在你觸發的動作寫盤（見 write_md 上方註解）；背景只更新正本，不排隊重試
  ReplyLand   例外：中心自己的新回覆在你沒在編輯時插在卷軸最上（既有位元組不動、不重排、不受 30 分鐘凍結）；存回舊畫面不算刪
  SeenBefore  StaleBase 只放過「從沒在你畫面上出現過」的單位（.scroll-snapshots 為證）；看過又不見＝你刪的，不補回
  WriteQueue延後的寫入（editing／quiet／conflict）落 {NAME}-queue.json，背景補寫到成功或明確失敗；answer 先就地等 60 秒；
              結果經 `drain --report` 或 h7 在對話一行回報（scroll_queue.py）
  AnswerInlinescroll answer：提問塊答覆接在原塊下（「答：」），正本寫 ai turn 且 sync 不收；asked 基準 sha 同步更新 → 原樣再送仍等答，加「閱」才清
  SentLedger中心 consume 送出當下記 SCROLL-sent.ndjson {uid, alias, 行雜湊}；seen_index 身分為主、雜湊後援，原檔重產不再出現（只存雜湊，不違反 SentOut）
  ReplyRef    （261028 D389.1；預設關，讀中心 scroll.reply_ref，缺欄沿用 AICORE_SCROLL_REPLY_REF）使用者常直接貼 plain 路徑回覆、沒走 /session-reply → sync（h3 收工自動跑）與 consume 先掃本 ACS
              使用者回覆檔（writer-main／writer-{本 ACS}／舊名 writer-discuss，含中心討論端轉來的使用者原話；以及各端 user turn），
              引用到的 turn → 該 turn 的單位視為已回、移出卷軸（同送出即清空：推進 consumed_seq、不留內容）。只認兩種寫法：
              行首（去 > 引用符）貼 turn 檔路徑、「(針對 turn N …)」標記；句中夾帶的路徑、⟨develop|…⟩／⟨callback|…⟩／⟨他 ACS|…⟩
              或含「非使用者原話」的子端回報、比該回覆檔更晚的 turn 都不算；不猜語意。待批單位不因路徑移出（只看 DecidedOut）
  DecidedLanded中心卷軸裡子卡結案回報的「要你決定」塊：子卡在回報來源 T1 之後，使用者回覆（含中心轉交原話，
              開頭須點名該輪或該回報檔）逐項表態到塊內每個候選（C1–C3／D7），或開發端 verdict: 寫了 D{N}.{候選} → 移出卷軸，
              下一份 /session-reply writer 末段一行「已落地，免再看」；判不出就留；你改過未送的塊照 Preserve 不動
  DecidedOut  （261028 D389.1）pending_y／待批單位的 D 編號經 sv.decided_ids 判已裁（verdict: 行、writer「> D… y」原話；
              silent／clarify 不算；與 ReaskGuard／callbacks 同一判準）→ 自動移出、不再重列；新待批首輪已裁者不記；
              VoidOut（261029）：verdict「D…=void」（作廢）亦算已裁，且 plain「要你決定」單位 {turn}/D{k}＝D{turn}.{k} 被作廢 → 一併移出
              兩者皆 Preserve 優先：你在卷軸上改過未送的單位不移出（回傳 preserved[]）；擴充編輯中延後（prune=deferred）
  AckUpto     （261028 D389.2）卷軸任何位置（通常是總回覆區）寫一行「270 以下閱」→ consume 時 turn 270 以下（含）的未改單位全當已閱清掉
              （含你最後存檔後才接上的；附帶報告隨其前一 turn）；同一份送出裡 270 之後的未改單位留在卷軸（你說還沒看到那裡）。
              寫法放寬、順序自然（自然語言，不用符號）：「270 以下閱」「270 以下都閱」「turn 270 以下閱」「270 以前閱」「270 以前都閱」
              「270 之前閱」「閱 270 以下」，全形數字可（NFKC）；須帶 以下／以前／之前（「270 閱」不算）；≤／<= 符號寫法刻意不收
              （使用者補充裁決：大於等於／小於等於有方向誤會），符號行當一般回覆文字。口令行本身不當回覆內容送出；
              改過的單位照常當回覆送（Preserve 優先，不被吞成已閱）；待批不收（需明確 y）。範圍＝與口令同一卷軸檔的全部單位，
              依各單位自己的 turn 編號（中心聚合多 ACS 時不加 acs 前綴、不跨卷軸檔）。
              中心卷軸分卡生效（261028 D316.2）：口令寫在某卡的節內＝只作用該卡；寫在總回覆區要帶卡名，
              不帶卡名＝只作用中心自己的單位（各 ACS 編號互不相干，防一句清掉別張卡）；前綴可寫卡名或子 ACS 全名／slug。回傳 ack_scopes＝{卡名|""(中心): N}。回傳 ack_upto／ack_cmd（口令額外清掉的數）／ack_beyond
  TakenBy     taken_by＝接管本 ACS 的中心 ACS 名（null＝一般）；永久直到撤管；被接管時本 ACS 照常寫自己的 SCROLL.json
              （不搬檔、不清空），中心讀子 SCROLL.json 聚合（r02 §五）；舊欄 scroll_target 讀入即轉 taken_by（相容）
              TakeoverTruthLaw（261115）：接管真相＝hub cards（卡欄 Takeover／檔頂 _takeover: all，判定入口 sv.taken_by）；
              taken_by 只是推導快取，scroll_store.load 讀入即以真相校正；SESSION.md hub_managed: true＝反正規化旗標
  TakeoverLate（261029 r09 ⑦，查核文件 035 漏收）被接管 ACS：來源 turn 寫於 taken_at 之後的 plain，即使編號在 sync floor（最後回覆）以下也照收；
              只在使用者回覆檔點名過該 turn（行首路徑／uid 標頭／「N plain」「turn N」「第 N 輪」，含接管中心回覆檔）時略過，證據記 sync.late_replied

子命令（皆輸出單一 JSON；寫入類預設 dry-run，--apply 才寫）：
  append  {acs} --path P [--path P2 …] [--group G] --apply   指定檔接尾
  sync    {acs} --apply                                      掃本輪新檔（plain／回報 plain／討論端與 solo 端 ai turn）自動接尾
                                                             ＋ReplyRef／DecidedOut 移出已回／已裁單位（answered[]／decided[]／pending_decided[]）
  render  {acs} --apply                                      未渲染單位接尾（缺檔則整份重產）
  rebuild {acs} [--only ID]… [--discard ID]… --apply        依正本重產閱讀面；改過的單位保留（Preserve），--discard 才重產
  tail    {acs} [--mark SEQS]                                擴充用：列未渲染單位文字；--mark 標已接進 buffer
  consume {acs} [選擇器…] [--paste FILE] [--role discuss|solo] [--to-develop] [--supplement S]… [--verbatim-all] --apply
                                                             收走：寫 writer turn → 送出單位清空；--paste＝PasteReply（對話框行首貼 plain 路徑＝點名該 turn）
  forward {acs} --turn REL [--turn REL2 …] --apply          把 consume 寫的 writer turn 登進 INBOX（＝session-send 給開發端）
  pending {acs} {list|add|resolve} [--id D --text T --src P] --apply
  target  {acs} [--set CENTER | --clear] --apply             接管登記：寫 hub cards 卡欄 Takeover（＋hub_managed、taken_by 快取；別名 takeover）
  status  {acs}
  hub     {中心名|中心 ACS} [--cards F] --apply               I25 中心聚合卷軸（scroll_hub.py）：依卡序收錄被接管子卡未清單位；
                                                             中心 consume 送出的子卡單位自動轉回子 ACS（writer turn＋清子卷軸）
  hub-gaps {中心}                                            r09 HubCover 缺口：被接管子卡單位中 hub plain 未涵蓋者（唯讀）
  hub-refresh {acs} --apply                                  D105.1 自動彙整（h3 收工 sync 後背景觸發；中心兩端進場亦跑）：
                                                             子 ACS → 重彙整接管它的每個中心（跨 repo）；中心 ACS → 彙整自己
本檔只 import session_views 的函式，不改其介面；session_views.py scroll … 轉呼本檔。
"""
import argparse
import contextlib
import datetime
import difflib
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if __name__ == "__main__":   # I44 P1：直接執行時登記成 scroll，scroll_hub／session_views 的 import scroll 取同一份（狀態在 scroll_store 單一處）
    sys.modules.setdefault("scroll", sys.modules[__name__])
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402


def set_scroll_name(name=None):
    """ScrollName（實作在 scroll_store）：改 store 的檔名常數並同步本模組的同名常數（scroll_hub 等以 sc.MD_NAME 讀）。"""
    name = _store.set_scroll_name(name)
    for k in _store.NAME_KEYS:
        globals()[k] = getattr(_store, k)
    return name


# ---------------------------------------------------------------- CLI

def build_parser():
    ap = argparse.ArgumentParser(prog="session_views.py scroll", description="ACS 卷軸（預設 dry-run）")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--name", dest="scroll_name", help="卷軸檔名（{NAME}.md／.json；預設 SCROLL，或環境變數 AICORE_SCROLL_NAME）")
    sub = ap.add_subparsers(dest="op", required=True)
    p = sub.add_parser("append", parents=[common]); p.add_argument("acs"); p.add_argument("--path", action="append", required=True)
    p.add_argument("--group", default="已回覆", choices=["已回覆", "已回報", "plain"])
    p.add_argument("--force", action="store_true", help="擴充編輯中仍直寫磁碟"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("sync", parents=[common]); p.add_argument("acs"); p.add_argument("--force", action="store_true")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("render", parents=[common]); p.add_argument("acs"); p.add_argument("--force", action="store_true")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("rebuild", parents=[common]); p.add_argument("acs")
    p.add_argument("--only", action="append", help="只重產這些單位（id 前綴：acs｜acs/turn｜acs/turn/item；可省略 acs）")
    p.add_argument("--discard", action="append", help="改過也重產（原改動留在 SCROLL-edits.ndjson）")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("tail", parents=[common]); p.add_argument("acs"); p.add_argument("--mark", help="已接進 buffer 的 seq，逗號分隔")
    p = sub.add_parser("answer", parents=[common]); p.add_argument("acs"); p.add_argument("uid", help="提問塊編號 {acs}/{turn}/{item}")
    p.add_argument("--from-file", required=True); p.add_argument("--role", default="discuss", choices=["discuss", "solo"]); p.add_argument("--ccs"); p.add_argument("--apply", action="store_true")
    p.add_argument("--wait-s", type=float, help="WriteQueue：編輯中先就地等幾秒（預設 60），仍寫不進去才排隊")
    p = sub.add_parser("ask-clear", parents=[common], help="已解釋過的提問塊整塊清掉（移出卷軸、離開等答清單、不再載回）")
    p.add_argument("acs"); p.add_argument("uid", nargs="+"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("drain", parents=[common], help="WriteQueue：補寫延後的卷軸寫入到成功或明確失敗")
    p.add_argument("acs"); p.add_argument("--report", action="store_true", help="結束時輸出結果一行（line）並標已回報"); p.add_argument("--timeout", type=float)
    p = sub.add_parser("write-report", parents=[common], help="WriteQueue：未回報的補寫結果一行（h7 注入用）；有待寫且補寫程序不在會重新拉起")
    p.add_argument("acs")
    p = sub.add_parser("snapshots", parents=[common]); p.add_argument("acs"); p.add_argument("--restore", type=int, help="還原第 N 新的快照（1＝最新）")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("consume", parents=[common]); p.add_argument("acs"); p.add_argument("--rings", default="now", choices=["now", "later", "only"], help="首頁檔專用：送完就響｜只列待響｜不送字只響欠的"); p.add_argument("--role", default="discuss", choices=["discuss", "solo"])
    p.add_argument("--to-develop", action="store_true", help="同時登 INBOX（＝session-send 給開發端）；送件當場算鈴（notify[]）")
    p.add_argument("--fast", action="store_true", help="FastClear：單次呼叫先清卷軸（等同 --apply）；需判斷的狀況自動退回乾跑（fast_held）")
    p.add_argument("--no-notify", action="store_true", help="AI 判定暫緩（未說完／使用者說先別動）：只投遞不算鈴，回覆須提示")
    p.add_argument("--verbatim-all", action="store_true", help="未改節也逐字附上（預設只列路徑於「已閱」行）")
    p.add_argument("--supplement", action="append", help="末段 + 補充行（如 verdict: D333.1=accept；≤3 條）")
    p.add_argument("sel", nargs="*", help="選擇器：389Q1｜389/Q1｜389Q1-389Q4｜389-401｜389Q3-391D1｜「389 到 401」；"
                   "可多個（空白／逗號分隔）；前置 ACS id／slug token＝其後選擇器所屬 ACS（中心卷軸）")
    p.add_argument("--chat-file", help="ChatFile：本輪 user turn（h7 寫）；附註＋對話原話逐字置頂併入同一份 writer（有 --paste 時不重複）")
    p.add_argument("--paste", help="PasteReply：使用者輸入檔（h7 寫的 user turn）；行首 plain 路徑＝點名該 turn，其餘字＝回覆")
    p.add_argument("--only", action="append", help=argparse.SUPPRESS)   # 已廢除：只為給遷移提示
    p.add_argument("--seen-quote", help="使用者明說點名的塊已閱的原話：只記進事件帳，不改判定")
    p.add_argument("--expect", type=int, help="NamedConfirm（D5595.1）：點名超過 5 塊且有沒改字的會先回 confirm 清單；使用者確認後帶清單的塊數 n 才送（沒先列過、對不上那份清單 → 重列）")
    p.add_argument("--auto", action="store_true", help="NoPreviewWhenSilent（D427.3）：乾跑結果無回覆／提問／標頭錯位／全文刪除（只有已閱或全未改）→ 同一呼叫直接 --apply；否則照常回乾跑")
    p.add_argument("--brief", action="store_true", help="回傳 JSON 瘦身（預覽 AI 原文行略、長 id 清單只留筆數）；寫出的 writer turn 不受影響")
    p.add_argument("--ccs"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("forward", parents=[common]); p.add_argument("acs"); p.add_argument("--turn", action="append", required=True)
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("pending", parents=[common]); p.add_argument("acs"); p.add_argument("pop", choices=["list", "add", "resolve"])
    p.add_argument("--id"); p.add_argument("--text"); p.add_argument("--src"); p.add_argument("--apply", action="store_true")
    for name in ("target", "takeover"):   # 接管登記 taken_by（takeover＝別名）
        p = sub.add_parser(name, parents=[common]); p.add_argument("acs"); p.add_argument("--set", dest="center")
        p.add_argument("--clear", action="store_true"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("status", parents=[common]); p.add_argument("acs")
    p = sub.add_parser("resplit", parents=[common], help="舊整 turn 單位依原檔 Q／D／T 編號改成逐 item 單位（改過未送的節不動）")
    p.add_argument("acs"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("hub", parents=[common], help="I25 中心聚合卷軸：依卡序收錄被接管子卡未清單位（中心名或中心 ACS）")
    p.add_argument("acs", metavar="中心"); p.add_argument("--cards", help="卡片檔路徑（預設該中心 hub-cards-{中心}.yaml）")
    p.add_argument("--add", nargs="+", help="你指定列入：{acs}[/turn[/item]]、{acs}/A-B（可多個）")
    p.add_argument("--drop", nargs="+", help="撤銷你指定展開（同選擇器寫法；只撤 --add／expand，不藏塊——藏塊用 scroll unit {中心} hide；沒點到任何展開 → result=missing、exit 2）")
    p.add_argument("--resort", action="store_true", help="你改過也全量重排（改過未送的單位與總回覆原文保留，只移位；版面改版時用）")
    p.add_argument("--force", action="store_true"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("expand", parents=[common], help="Expand（261105 I37 LineCap）：中心卷軸被行數上限省略的 ACS／turn／item 優先顯示（＝hub --add；仍守上限）")
    p.add_argument("acs", metavar="中心"); p.add_argument("sel", nargs="+", help="{acs}[/turn[/item]]、{acs}/A-B（同 hub --add）")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("focus", parents=[common], help="FocusLaw：中心卷軸只看這些卡；無參數＝查名單、--clear＝取消")
    p.add_argument("acs", metavar="中心"); p.add_argument("cards", nargs="*", help="名單 ACS（可跨 repo）")
    p.add_argument("--clear", action="store_true"); p.add_argument("--source", help="來源 acs:turn（記進中心設定帳）")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("pointer-status", parents=[common], help="PointerStatus（261109 交辦 289）：指標是否在中心卷軸上；不在的附原因")
    p.add_argument("acs", help="中心名或 ACS"); p.add_argument("pointers", nargs="+"); p.add_argument("--ensure", action="store_true", help="AutoShow：規則藏的自動 show（scroll_want）")
    p = sub.add_parser("hub-gaps", parents=[common], help="r09 HubCover：被接管子卡單位中 hub plain 尚未涵蓋者（hub 討論端補 plain 用；唯讀）")
    p.add_argument("acs", metavar="中心"); p.add_argument("--cards")
    p = sub.add_parser("hub-refresh", parents=[common], help="D105.1 自動彙整：子 ACS → 重彙整接管它的中心；中心 ACS → 彙整自己")
    p.add_argument("acs"); p.add_argument("--apply", action="store_true")
    __import__("scroll_ledger").add_parser(sub, common); __import__("scroll_relay").add_parser(sub, common)   # LedgerOpLaw（261112）：中心卷軸帳本維護入口
    p = sub.add_parser("find", parents=[common]); p.add_argument("acs"); p.add_argument("--q", action="append", required=True, help="使用者問到的事（關鍵字，可重複）")
    return ap


def main(argv=None):
    n0 = _USER_ACT[0]
    REPLY_ONLY_HIT[0] = False
    try:
        return _main(argv)
    finally:
        _USER_ACT[0] = n0   # 同程序多次呼叫（測試／佇列）不外漏
        __import__("scroll_relay").trail_flush()   # ProdTrailLaw（261110）；中心送出已交背景 → 交 drainer（ReplyRelay 261113）


def _main(argv=None):
    ap = build_parser()
    a, extra = ap.parse_known_args(argv)
    if extra and a.op == "consume" and not [x for x in extra if x.startswith("--")]:
        a.sel = (a.sel or []) + extra   # 選擇器夾在旗標後（consume acs --role solo 389Q1）
    elif extra:
        ap.error("unrecognized arguments: %s" % " ".join(extra))
    if a.op in ("expand", "collect", "rebuild", "answer", "ask-clear", "hub", "focus", "unit"):
        _USER_ACT[0] += 1   # ReplyOnly：你明說的動作（展開／重排／重產／答覆）可寫中心卷軸；consume 另在送出段包 user_act()
    try:
        if a.scroll_name:
            set_scroll_name(a.scroll_name)
        import scroll_queue as sq
        if a.op == "drain":
            d = sq.drain(a.acs, a.timeout)
            return sv._emit(sq.report(d) if a.report else {"result": "ok"})
        if a.op == "write-report":
            return sv._emit(sq.report(_resolve(a.acs)[0], a.acs))
        if a.op == "resplit":
            r = resplit(_resolve(a.acs)[0], a.apply)
            return sv._emit(sq.after_cli("resplit", a.acs, r, {}) if a.apply else r)
        if a.op == "pointer-status":
            import scroll_hub
            cdir = scroll_hub.resolve_center(a.acs)[0] if not ACS_ID_RE.match(a.acs) else _resolve(a.acs)[0]
            rows = __import__("scroll_want").ensure(cdir, a.pointers) if a.ensure else [scroll_hub.pointer_status(cdir, x) for x in a.pointers]
            return sv._emit({"result": "ok", "all_shown": all(r["shown"] for r in rows), "pointers": rows})
        if a.op == "focus":   # 不排補寫佇列：撞上你編輯就延到下一次 /session-reply（不背景硬寫）
            import scroll_hub
            r = scroll_hub.focus(a.acs, a.cards, a.clear, a.apply, a.source)
            sv._emit(r)
            return 2 if r.get("result") == "拒絕" else 0
        if a.op == "hub-gaps":
            import scroll_hub
            return sv._emit(scroll_hub.gaps_report(a.acs, a.cards))
        if a.op == "relay":   # ReplyRelay（261113 i10）：中心送出後的背景轉送
            return __import__("scroll_relay").cli(a)
        if a.op in ("hub", "expand", "collect", "unit"):   # 中心卷軸展開／補收／彙整／帳本入口（LedgerOpLaw 261112：本體在 scroll_ledger.cli）
            return __import__("scroll_ledger").cli(a, sq)
        if a.op == "hub-refresh":
            import scroll_hub
            r = scroll_hub.refresh(a.acs, a.apply)
            return sv._emit(sq.after_cli("hub-refresh", a.acs, r, {}) if a.apply else r)
        acs_dir, _ = _resolve(a.acs)
        if a.op == "append":
            got, bad = [], []
            for p in a.path:   # AppendPathGuard（261106 I39）：repo 根相對（.ai-core/…）或 ACS 相對（turns/…）都認；都找不到就拒絕，不寫無 item 的壞條目
                f = append_file(acs_dir, p)
                (got if f else bad).append(f or p)
            if bad:
                sv._emit({"result": "拒絕", "missing": bad,
                          "why": "找不到檔案；--path 寫 repo 根相對（.ai-core/sessions/{acs}/turns/…）、ACS 相對（turns/…）或絕對路徑"})
                return 2
            items = [{"group": a.group, "path": rel_of(acs_dir, f)} for f in got]
            r = append(acs_dir, items, a.apply, a.force)
            return sv._emit(sq.after_cli("render", a.acs, r, {"force": a.force}, acs_dir) if a.apply else r)   # 單位已入正本，只差接尾
        if a.op == "sync":
            r = sync(acs_dir, a.apply, a.force)
            return sv._emit(sq.after_cli("sync", a.acs, r, {"force": a.force}, acs_dir) if a.apply else r)
        if a.op == "render":
            r = render(acs_dir, a.apply, a.force)
            return sv._emit(sq.after_cli("render", a.acs, r, {"force": a.force}, acs_dir) if a.apply else r)
        if a.op == "rebuild":
            r = rebuild(acs_dir, a.apply, a.only, a.discard)
            return sv._emit(sq.after_cli("rebuild", a.acs, r, {"only": a.only, "discard": a.discard}, acs_dir) if a.apply else r)
        if a.op == "snapshots":
            return sv._emit(snapshots(acs_dir, a.restore, a.apply))
        if a.op == "tail":
            # AsciiTail（261105）：擴充讀 stdout 若逐塊解碼，非 ASCII 跨塊即成 U+FFFD → 一律 \\u 跳脫輸出（舊版擴充免重裝即安全）
            print(json.dumps(tail(acs_dir, [int(x) for x in a.mark.split(",") if x.strip()] if a.mark else None), ensure_ascii=True))
            return 0
        if a.op == "consume":
            return __import__("scroll_consume_cli").run(a, acs_dir)
        if a.op == "forward":
            r = forward(acs_dir, a.turn, a.apply)
            return sv._emit(ring_after(r, acs_dir.name) if a.apply else r)
        if a.op == "answer":
            text = Path(a.from_file).read_text(encoding="utf-8")
            if not a.apply:
                return sv._emit(answer(acs_dir, a.uid, text, False, a.role, a.ccs))
            return sv._emit(sq.answer_wait(acs_dir, a.acs, a.uid, text, a.role, a.ccs, a.wait_s))
        if a.op == "ask-clear":
            r = ask_clear(acs_dir, a.uid, a.apply)
            return sv._emit(sq.after_cli("ask-clear", a.acs, r, {"uids": a.uid}, acs_dir) if a.apply else r)
        if a.op == "pending":
            return sv._emit(pending(acs_dir, a.pop, a.id, a.text, a.src, a.apply))
        if a.op in ("target", "takeover"):
            return sv._emit(set_target(acs_dir, a.center, a.clear, a.apply))
        if a.op == "find":
            return sv._emit(find(acs_dir, a.q))
        return sv._emit(status(acs_dir))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


# I44 P4 門面：函式本體在下列模組（依相依序），本檔保留同名綁定與 CLI；對本模組屬性的指派同步到定義模組（scroll_facade）
import scroll_facade as _facade  # noqa: E402
import scroll_model  # noqa: E402
import scroll_flush  # noqa: E402
import scroll_ingest  # noqa: E402
import scroll_refs  # noqa: E402
import scroll_parse  # noqa: E402
import scroll_plan, scroll_qmark  # noqa: E401,E402
import scroll_reply  # noqa: E402

_facade.install(__name__, [_store, scroll_model, scroll_flush, scroll_ingest, scroll_refs, scroll_parse, scroll_plan,
                           scroll_qmark, scroll_reply])


if __name__ == "__main__":
    sys.exit(main())
