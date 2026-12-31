#!/usr/bin/env python3
"""AuditAll — 影片總 audit 入口：一次跑完所有機械閘，列不過項與該串的修補 skill（i152 R5）。

SSOT：video-audit/SKILL.md Step 4.5 AuditAllLaw
閘（各自 SSOT 不變，本檔只編排）：
  展示片（design/room.json）走 demo 組：只跑 Integrity／Tech／Bilingual（demo_gate.py），其餘標「不適用（展示片）」，戳記 profile=demo。
  Complete／Pool／Source／Bilingual／Barrier（video-audit）＋Depth（teach-style）＋Recall（videos-contract）＋Stance（teach-style mind_stance_lint）＋Route（頻道／人聲語言帳）＋Pace＋Cover（長片封面三語齊備＋單張規格＋背景空洞，261130／261226，渲後才判）＋Integrity（integrity_gate：Cast／SubCoverage／BedAudible，i156 B11）＋Card（note-concept-card）＋StoryRoom（AI 大腦故事片結尾客廳幕，非故事片印 SKIP 原因）＋Feedback（videos-contract review_notes：審片意見逐條全關＋回歸重驗）
AuditWaiver（261123）：片目錄 vN/design/audit-waiver.json 逐條 {gate, code, reason, verdict_ref, by}；只有使用者已裁定的內容閘警告可豁免。
  命中的不過項（該閘不過碼全被豁免）改判 WAIVED（⚠，不擋），仍列報告與戳記並帶理由；未列者照常擋。
WarnDemoteLaw（261123）：Recall 整閘、Bilingual L1／L4／Q1–Q3、Source S1／S5／S6／S7、Pool P1–P3、Ui U3、Hook H0／H4／H5（弱證據：畫面變化數、訂閱請求、缺資料）只警告不擋（不過碼須全在警告集才降級，混有他碼照常擋；L2／L3／N1 等其餘碼語意不變）；結果標 warned、戳記記 warned。reason／verdict_ref／by(=user) 必填；
  安全／個資／授權類（P*／LG*／secret／pii／license 碼，及 Stance 閘）一律拒收；不過碼無法解析的閘（Pace／Integrity 等）不可豁免；Route 閘碼＝RT1 頻道歸屬不符／RT2 人聲語言不符。
PreRenderAuditLaw（261127，SSOT＝video-audit/references/prerender-audit.formula.md）：`--prerender`＝渲前入佇列預檢，
  只用講稿／spec／配音／組片資料判（不看成片）；不過＝不准入渲染佇列。各閘渲前差異見 PRERENDER_ARGV；渲後才判得了的只剩
  Integrity BedAudible（成片音軌）／K1（渲染時間）、SubCoverage 與 StoryRoom SR5（缺 design/outro.cues.json 時）、Feedback F2／渲染產物 F3。
  完整渲前預檢寫 vN/work/prerender-stamp.json（不寫 audit-stamp，上傳閘只認渲後完整審核）。
用法：
  audit_all.py DIR [DIR ...] [--only G1,G2] [--skip G] [--json] [--prerender]
exit 1＝任一片任一閘不過；閘本身出錯（例外／崩潰）＝不過，不當通過。
AuditStamp：未帶 --only／--skip 的完整審核，每片寫 vN/work/audit-stamp.json（pass／fail／at_epoch）；
drive-upload FinishedGate 讀此戳記：缺戳、未過、戳記早於成品 mp4 → 一律不上傳。修補迴圈由 video-audit skill 執行：依 route 串 skill → 重跑本檔 → 全 PASS 才停。
"""
from __future__ import annotations

import argparse, json, re, subprocess, sys  # noqa: E401  SizeLaw 行數上限，合併標準庫 import
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SK = HERE.parents[1]
GATES = {   # 名: (argv 產生器, 不過時串的 skill)
    "Complete": (lambda d, s: [HERE / "complete_gate.py", d], "teach-style DepthGate／MergeLaw；video-update 重寫稿"),
    "Pool": (lambda d, s: [HERE / "pool_gate.py", d], "note-complete 補來源池；講稿補 `## 來源映射`"),
    "Source": (lambda d, s: [HERE / "source_gate.py", d], "SourceLaw：/task-run -w research 找 L1–L2，改 publish/sources.md；說錯→FixNow"),
    "Bilingual": (lambda d, s: [HERE / "bilingual_gate.py", d], "video-subtitle／video-endcard-template"),
    "NameReading": (lambda d, s: [HERE / "name_reading_gate.py", d], "NameReadingGate（i265）：重跑 text-to-speech tts_segments（預設讀音詞表），只重生含專名的段"),
    "OutroVoice": (lambda d, s: [HERE / "outro_voice_gate.py", d], "OutroVoiceGate：頻道有核可預錄收尾人聲 → OV1 講稿結尾補自介句（video-update）重配；OV2 以 rerun_v6_chain.sh 帶頻道重接片（outro_cues --sig-intro＋splice --outro-voice）"),
    "PitSync": (lambda d, s: [HERE / "pit_sync_gate.py", d], "PitSyncLaw：design/endcard.yaml 每個 pits 補 at（講稿片語），再重渲片尾 render_outro＋splice_outro"),
    "Barrier": (lambda d, s: [HERE / "barrier_gate.py", d], "note-prereq → video_slate.py add／prereq／seq；講稿補 `## 前備鋪陳`／`## 架構節點`"),
    "Depth": (lambda d, s: [SK / "teach-style/scripts/depth_engine.py", s], "note-concept-card lineage → 講稿 `## 概念演化鏈`；過薄→併題"),
    "Recall": (lambda d, s: [SK / "videos-contract/scripts/video_recall.py", "check", s], "videos-contract RecallLaw 改回顧句"),
    "Stance": (lambda d, s: [SK / "teach-style/scripts/mind_stance_lint.py", d], "teach-style MindStanceLaw／PrivacySafetyLaw：刪否定總結句、補「我的體悟」、個資改寫（creator-profile privacy_never_mention）"),
    "Integrity": (lambda d, s: [HERE / "integrity_gate.py", d], "IntegrityGate（i156 B11）：cast.md 照 cast.template.md 重抄→build_v6；缺字幕段重跑 clause_cues／outro_cues；配樂 mix_v6 --bed 調高；K1 渲染器規則未套用（kit-rules.json）→ video-create 重跑 run_v6 重渲"),
    "Route": (lambda d, s: [HERE / "route_gate.py", d], "ChannelRouteLaw／VoiceLangGate（channel-voice-ledger.yaml）：video_slate.py channel --to … 改歸頻道；人聲語言不符→改講稿語言重配（video-create／text-to-speech）"),
    "Pace": (lambda d, s: [HERE / "pace_gate.py", d], "text-to-speech pace_fit.py --apply（先砍停頓再調 rate）；含停頓過快→加長【靜】；缺 speech-stats.json→重跑 speech_stats"),
    "Figure": (lambda d, s: [HERE / "figure_gate.py", d], "FigureGate（261128 客廳人物閃爍）：F1 beats 涵蓋缺口→重跑 build_v6；F2 成片人物閃現／透明度凹陷→查該時刻拍點與姿勢切換、確認渲染器已含 NoOpacityDipLaw／SofaSameRoomLaw 後重渲"),
    "Hook": (lambda d, s: [HERE / "hook_gate.py", d], "HookGate（261126 開頭鉤子調研）：H1 前 5 秒不放問候／自介／頻道詞；H2 前 5 秒要有旁白或字幕（標題卡別佔開頭）；H3 標題關鍵詞在前 30 秒字幕重現（video-script-template 開頭公式）→ video-update 改講稿開頭重配；H4／H5 只警告"),
    "Ui": (lambda d, s: [SK / "teach-style/scripts/ui_gate.py", "check", d], "UiGate U1–U10＋v7 片 U11／U12＋U13–U16 LegibleUiLaw（英主中輔／內部代號／空殼圖／資訊密度，§14；teach-ui-catalog §1 能量排序／§2 觸發表／§10 BgMixLaw／§11 v7 動態覆蓋與背景動態感）：teach-style 照 §2 觸發表改 design/spec.py 的 el（字卡換 table／scale／flow…）、背景補 image／clip／prop；video-create 重跑 build_v6 再渲染。ui_legacy 豁免已取消（261123）"),
    "StoryRoom": (lambda d, s: [HERE / "story_room_gate.py", d], "StoryRoomOutroLaw（261126 審片 004／005）：AI 大腦故事片結尾補主持人＋大 UU 客廳閒聊幕（video-fiction-chat-template 寫 design/fiction-chat.yaml，聲明後 ≥ 1 來回互動／吐槽）→ video-update 改講稿重配；SR4＝shots.md 補 bg sofa 幕（id fiction-chat）→ video-create 重渲"),
    "Feedback": (lambda d, s: [SK / "videos-contract/scripts/review_notes.py", "gate", d], "ReviewNotesLaw：review_notes.py list --pending 看哪幾條沒關 → 逐條修完 fix --ref → 對照新版截圖／ASR／時間碼 verify --evidence（UI 類加 --present 回歸）；F0＝review_notes.py ingest 先回填；F3 回歸失敗＝修過的又在新版消失 → reopen 重修"),
    "ReviewPack": (lambda d, s: [HERE / "review_pack_gate.py", "check", (d.parent if re.fullmatch(r"v\d+", Path(d).name) else d)], "ReviewPackGate（261126）：照 video-review-template 補齊 review-*/ 三檔（formula-def／script／review）＋spec 圖；RP0 無審閱包只警告不擋，其餘 FAIL → video-review-template 重出審閱包"),
    "Cover": (lambda d, s: [SK / "video-thumbnail/scripts/thumb.py", "cover", (d.parent if re.fullmatch(r"v\d+", Path(d).name) else d)], "CoverGate（261130；261226 擴及所有頻道長片＋單張規格閘）：封面缺英文／繁中／簡中任一版 → video-thumbnail 補該語 thumb.final.{lang}.vN.jpg（三語各出）；背景空洞（近單色格占比過高）→ 換細節多的場景圖或加主題元件重產封面；已公開片只警告不擋"),
    "Card": (None, "note-concept-card（缺欄自動串 note-complete／research）"),
    "Persona": (lambda d, s: [HERE / "facets.py", "persona", s], "人與氛圍（host-uu P1）：中段補主持人↔UU 互動（UU 點盲點／考倒主持人／吃貨梗），video-update 改講稿重配"),
}
import facets as FC  # noqa: E402  五面向分組（AuditFacetLaw，261123 i908／i915）


def _cues_fresh(d) -> bool:
    """design/outro.cues.json 存在且不舊於正片字幕 clauses → SubCoverage／SR5 渲前可判。"""
    d = Path(d)
    oc = d / "design" / "outro.cues.json"
    cl = sorted((d / "subs").glob("*.clauses.json"))
    return oc.is_file() and (not cl or oc.stat().st_mtime >= max(c.stat().st_mtime for c in cl))


def _built_dur(d) -> list:
    """C5 片長：組片 comp/page.meta.json 比 out/*.mp4 新 → 用組片秒數（舊成片長度不代表這版）。"""
    d = Path(d)
    m = d / "comp" / "page.meta.json"
    if not m.is_file():
        return []
    mp4 = list((d / "out").glob("*.mp4")) if (d / "out").is_dir() else []
    if mp4 and max(x.stat().st_mtime for x in mp4) > m.stat().st_mtime:
        return []
    try:
        return ["--duration", str(float(json.loads(m.read_text(encoding="utf-8"))["dur"]))]
    except (ValueError, KeyError, OSError):
        return []


PRERENDER_ARGV = {   # 渲前版 argv（PreRenderAuditLaw）；未列者渲前渲後同一條指令
    "Complete": lambda d, s: [HERE / "complete_gate.py", d, *_built_dur(d)],
    "Integrity": lambda d, s: [HERE / "integrity_gate.py", d, "--only", "cast,content" + (",sub" if _cues_fresh(d) else "")],
    "Feedback": lambda d, s: [SK / "videos-contract/scripts/review_notes.py", "gate", d, "--pre-render"],
    "Figure": lambda d, s: [HERE / "figure_gate.py", d, "--only", "data"],
    "PitSync": lambda d, s: [HERE / "pit_sync_gate.py", d, "--prerender"],
    "OutroVoice": lambda d, s: [HERE / "outro_voice_gate.py", d, "--prerender"],   # OV2 看重產後的 cues，渲前只判 OV1 自介句   # F2 抽幀要成片，渲前只判 F1 資料層
}


UI_OK_EXIT = (0, 3)   # ui_gate：PASS 0／WARN 3 不擋；FAIL 5 擋
WARN_EXIT_GATES = {"Ui": UI_OK_EXIT, "ReviewPack": (0, 3)}   # review_pack_gate：PASS 0／WARN 3 不擋；FAIL 1 擋
GATESET_VERSION = "15-reviewed-script-diff"   # 閘集內容變動（新增閘或改判定）時手動升版；與閘名一起算 hash 寫進戳記


def gateset_hash() -> str:
    """AuditStamp 的閘集指紋：閘名＋GATESET_VERSION。閘集變動 → 指紋變 → 舊戳記失效（stamp_current 回 False）。"""
    import hashlib
    return hashlib.sha1((GATESET_VERSION + "|" + ",".join(sorted(GATES))).encode()).hexdigest()[:12]


def stamp_current(stamp: dict) -> bool:
    """戳記帶的 gateset 等於現行閘集才算有效；舊戳記（無此欄）一律失效。AuditGate（drive_gate.audit_state）須呼叫。"""
    return isinstance(stamp, dict) and stamp.get("gateset") == gateset_hash()


# ---- AuditWaiver（261123）----
WAIVER_FILE = Path("design") / "audit-waiver.json"
WAIVER_FIELDS = ("gate", "code", "reason", "verdict_ref", "by")
NEVER_WAIVE_CODE = re.compile(r"^(P\d+|LG\d*|.*(secret|pii|privacy|license|licence|credential).*)$", re.I)
NEVER_WAIVE_GATE = ("Stance", "Card_secret")   # Stance＝個資／安全（PrivacySafetyLaw）
WAIVER_BY = ("user", "使用者")
GATE_ALIAS = {"Complete": ("Complete",)}       # 豁免 gate 欄須等於不過的閘名


def load_waivers(vdir: Path) -> tuple[list[dict], list[str]]:
    """回 (有效豁免, 拒收原因)。檔缺＝兩者皆空；壞檔＝全拒收（不豁免）。"""
    f = Path(vdir) / WAIVER_FILE
    if not f.is_file():
        return [], []
    try:
        raw = json.loads(f.read_text(encoding="utf-8"))
        items = raw.get("waivers", []) if isinstance(raw, dict) else raw
        assert isinstance(items, list)
    except Exception as e:
        return [], [f"audit-waiver.json 無法解析：{type(e).__name__}"]
    ok, bad = [], []
    for i, w in enumerate(items, 1):
        if not isinstance(w, dict):
            bad.append(f"#{i} 非物件")
            continue
        miss = [k for k in WAIVER_FIELDS if not str(w.get(k, "")).strip()]
        if miss:
            bad.append(f"#{i} {w.get('gate')}/{w.get('code')} 缺必填欄：{'、'.join(miss)}")
        elif str(w["by"]).strip().lower() not in WAIVER_BY:
            bad.append(f"#{i} {w['gate']}/{w['code']} by 須為使用者（禁 AI 自行豁免）")
        elif w["gate"] in NEVER_WAIVE_GATE or NEVER_WAIVE_CODE.match(str(w["code"]).strip()):
            bad.append(f"#{i} {w['gate']}/{w['code']} 屬安全／個資／授權類，不得豁免")
        else:
            ok.append({k: str(w[k]).strip() for k in WAIVER_FIELDS})
    return ok, bad


def fail_codes(text: str) -> set[str]:
    """從閘輸出解析不過碼：`FAIL C3_complete、D8`／`FAIL A,B` 行與 `hard_fail=['D8']`。解不出＝空集合＝不可豁免。"""
    codes: set[str] = set()
    for m in re.finditer(r"FAIL[ \t]+([^\n]*)", text):
        codes |= set(re.findall(r"\b([A-Z]{1,3}\d+)", m.group(1)))
    for m in re.finditer(r"hard_fail=\[([^\]]*)\]", text):
        codes |= set(re.findall(r"([A-Z]{1,3}\d+)", m.group(1)))
    return codes


def apply_waiver(gate: str, text: str, waivers: list[dict]) -> list[dict] | None:
    """該閘不過碼全被豁免才回命中清單，否則 None（照常擋）。"""
    codes = fail_codes(text)
    if not codes:
        return None
    hit = []
    for c in sorted(codes):
        w = next((x for x in waivers if x["gate"] == gate and x["code"].upper() == c.upper()), None)
        if w is None:
            return None
        hit.append(w)
    return hit


# ---- WarnDemoteLaw（261123 方案 §4 降級表）：下列碼只警告不擋；不過碼須全落在警告集才降級，混有其他碼照常擋 ----
WARN_CODES = {"Source": {"S1", "S5", "S6", "S7"}, "Pool": {"P1", "P2", "P3"}, "Ui": {"U3"}, "Hook": {"H0", "H4", "H5"}, "Bilingual": {"L1", "L4", "Q1", "Q2", "Q3"}}   # Bilingual 的 L2／L3／L3b／N1 仍擋
WARN_WHOLE = {"Recall": (1,)}   # 整閘降級（無碼）：只認閘自身判 FAIL（exit 1）；崩潰／參數錯誤仍擋


def gate_codes(gate: str, text: str) -> set[str]:
    """不過碼（供降級判定）：通用 fail_codes＋Bilingual 的 `❌ ID` 行。"""
    codes = fail_codes(text)
    if gate == "Bilingual":
        codes |= set(re.findall(r"^\s*❌\s+([A-Za-z][\w-]*)", text, re.M))
    return codes


def demote_to_warn(gate: str, rc: int, text: str, require_map: bool = False) -> bool:
    """WarnDemoteLaw：不過碼全在降級表＝降 WARN 不擋；解不出碼或帶 Traceback＝照擋。"""
    if "Traceback (most recent call last)" in text:
        return False
    if gate in WARN_WHOLE:
        return rc in WARN_WHOLE[gate]
    codes = gate_codes(gate, text)
    if require_map and gate == "Pool" and "P2" in codes:
        return False
    return bool(codes) and codes <= WARN_CODES.get(gate, set())


def script_of(d: Path) -> Path:
    """最新版本優先：vN/design/script.md（N 最大）≻ 根 design/script.md。"""
    vs = sorted(d.glob("v*/design/script.md"), key=lambda p: int(re.sub(r"\D", "", p.parts[-3]) or 0))
    if vs:
        return vs[-1]
    root = d / "design" / "script.md"
    if not root.is_file():   # 審閱包階段（尚無 design/）：讀最新 review-*/script.md 的講稿段（格式同 design 講稿）
        packs = sorted(x / "script.md" for x in d.glob("review-*") if (x / "script.md").is_file())
        if packs:
            return packs[-1]
    return root


def card_gate(scr: Path) -> tuple[bool, str]:
    m = re.search(r"^concept_card:\s*[\"']?([^\"'\n]+)", scr.read_text(encoding="utf-8") if scr.is_file() else "", re.M)
    if not m:
        return False, "講稿 frontmatter 缺 concept_card:（教學片一律必附概念卡，261123 i907）"
    p = Path(m.group(1).strip())
    if not p.is_absolute():
        p = next((b / p for b in [scr.parent, *scr.parents, Path.home()] if (b / p).is_file()), p)   # 影子目錄（/tmp）往上找不到 → 退家目錄（.ai-core/…）
    if not p.is_file():
        return False, f"概念卡不存在：{p}"
    cc = SK / "note-concept-card/scripts/cc_card.py"
    r = subprocess.run([sys.executable, cc, "check", p], capture_output=True, text=True)
    if r.returncode != 0:   # 卡片自身缺欄／超長
        return False, "／".join(x.strip() for x in r.stdout.strip().splitlines()[1:4]) or r.stdout.strip()[-200:]
    r = subprocess.run([sys.executable, cc, "match", p, scr], capture_output=True, text=True)   # CardMatch：卡↔講稿對得上
    return r.returncode == 0, "" if r.returncode == 0 else "／".join(x.strip() for x in r.stdout.strip().splitlines()[:3])[:300]


LESSON_ONLY = ("Complete", "Pool", "Barrier", "Depth", "Card")
STORY_ONLY = ("Pace",)   # 教學片語速已在 Complete C4；Pace 閘補故事片（不跑 Complete）的缺口，避免與 C4 重複判
SLATE = Path.home() / ".ai-core" / "personas" / "ray" / "ledgers" / "video-slate.yaml"


def genre_of(slug: str) -> str:
    """帳本 slate.genre（唯讀）；topic 名含 story 也視為故事片。故事片略過 LESSON_ONLY，其餘片略過 STORY_ONLY。"""
    try:
        import yaml
        its = (yaml.safe_load(SLATE.read_text(encoding="utf-8")) or {}).get("items") or []
    except Exception:
        return ""
    v = next((x for x in its if x.get("section") == "slate" and x.get("video") == slug), {})
    return v.get("genre") or ("story" if "story" in str(v.get("topic", "")) else "")


DEMO_GATES = ("Integrity", "Tech", "Bilingual")   # 展示片適用閘（DemoProfileLaw）；其餘一律「不適用（展示片）」


_DEMO_SPEC = re.compile(r"""['"]demo['"]\s*:\s*True""")


def _is_demo(vd: Path) -> bool:
    """room-kit 展示片（design/room.json）或 v6／v7 樣片 spec 標 'demo': True（DemoSpecLaw 261125：架構樣片無講稿主題卡／來源池，只驗成品）。"""
    if (vd / "design" / "room.json").is_file():
        return True
    sp = vd / "design" / "spec.py"
    return sp.is_file() and bool(_DEMO_SPEC.search(sp.read_text(encoding="utf-8", errors="ignore")))


def demo_vdir(d: Path) -> Path | None:
    """片種偵測：展示片（_is_demo）→ 回版本目錄；d 可為 vN 或製作目錄（取 N 最大者）。教學片回 None。"""
    if _is_demo(d):
        return d
    vs = sorted((p for p in d.glob("v*") if p.is_dir() and re.fullmatch(r"v\d+", p.name)), key=lambda p: int(p.name[1:]))
    if vs and _is_demo(vs[-1]):
        return vs[-1]
    rj = sorted(d.glob("v*/design/room.json"), key=lambda p: int(re.sub(r"\D", "", p.parts[-3]) or 0))   # 舊行為：最大版號的 room.json
    return rj[-1].parent.parent if rj else None


def run_demo(d: Path, vd: Path, names: list[str]) -> dict:
    import demo_gate
    want = [n for n in names if n in DEMO_GATES]
    try:
        raw = demo_gate.run(vd, tuple(n.lower() for n in want))
    except Exception as e:   # 閘出錯＝不過
        raw = {n: {"ok": False, "msg": f"閘出錯：{type(e).__name__}: {e}"[:300]} for n in want}
    out = {n: {"ok": raw[n]["ok"], "msg": "" if raw[n]["ok"] else raw[n]["msg"],
               "route": "" if raw[n]["ok"] else "展示片：改 room.json／重跑 build_room 與渲染（video-create room-kit）"} for n in want if n in raw}
    na = [n for n in GATES if n not in DEMO_GATES]
    return {"dir": str(d), "vdir": str(vd), "script": "", "genre": "demo", "profile": "demo", "gates": out, "na": na, "fail": [k for k, v in out.items() if not v["ok"]]}


def _exec_gate(n: str, vdir, scr, prerender: bool, script_mode: bool, require_map: bool,
               current_artifacts: bool = False) -> tuple[bool, str, str, int]:
    """跑單一閘 → (ok, msg, raw_out, rc)；閘出錯＝不過。"""
    raw_out, rc = "", 0
    try:
        if n == "Card":
            ok, msg = card_gate(scr)
        elif n == "Ui" and not (Path(vdir) / "design" / "spec.py").is_file():
            ok, msg = True, ""   # 無 v6 分鏡 spec（非 v6 製作片）＝不適用
        else:
            argv = (PRERENDER_ARGV.get(n) if prerender else None) or GATES[n][0]
            av = list(map(str, argv(vdir, scr)))
            if script_mode and n == "Complete":   # 交審稿面閘：未配音／台詞與舊配音不一致 → C4 豁免（顯式列出；渲前／成片審核不傳）
                if current_artifacts:
                    av.append("--current-artifacts")
                av.append("--defer-unvoiced")
            if require_map and n == "Pool":
                av.append("--require-map")
            r = subprocess.run([sys.executable, *av], capture_output=True, text=True)
            ok = r.returncode == 0 or r.returncode in WARN_EXIT_GATES.get(n, ())
            raw_out, rc = r.stdout + r.stderr, r.returncode
            lines = [x for x in raw_out.splitlines() if "不過" in x or "FAIL" in x or "過薄" in x or "Error" in x]
            if require_map and n == "Pool" and "P2" in gate_codes(n, raw_out):
                lines += [x for x in raw_out.splitlines() if x.startswith("  P2 ")]
            if n == "Ui":   # 只列 FAIL 行（帶 U 碼，供 audit-waiver 辨識）
                lines = [x for x in lines if x.lstrip().startswith("FAIL")] or lines
            msg = "／".join(x.strip() for x in lines[:3])[:300] or ("" if ok else f"閘出錯（exit {r.returncode}）")
    except Exception as e:   # 閘出錯＝不過
        ok, msg = False, f"閘出錯：{type(e).__name__}: {e}"[:300]
    return ok, msg, raw_out, rc


def run_one(d: Path, names: list[str], prerender: bool = False, script_mode: bool = False, require_map: bool = False,
            current_artifacts: bool = False) -> dict:
    dv = demo_vdir(d)
    if dv is not None:
        return run_demo(d, dv, names)
    scr, out = script_of(d), {}
    vdir = scr.parent.parent if scr.is_file() else d       # 版本目錄給各閘（complete_gate 不自解 vN）
    genre = genre_of(d.name if not re.fullmatch(r"v\d+", d.name) else d.parent.name)
    if genre == "story":
        names = [n for n in names if n not in LESSON_ONLY]
    else:
        names = [n for n in names if n not in STORY_ONLY]
    names = [n for n in names if not (prerender and n == "Cover")]   # 封面渲後才出 final，渲前預檢不判
    waivers, waiver_bad = load_waivers(vdir)
    for n in names:
        ok, msg, raw_out, rc = _exec_gate(n, vdir, scr, prerender, script_mode, require_map, current_artifacts)
        out[n] = {"ok": ok, "msg": "" if ok else msg, "route": "" if ok else GATES[n][1]}
        if script_mode and n == "Complete":
            out[n]["measurements"] = [x.strip() for x in raw_out.splitlines() if x.startswith(("  C1 ", "  C5 "))]
        sk = [x.strip() for x in raw_out.splitlines() if "SKIP（豁免）" in x]
        if sk:
            out[n]["skipped"] = sk
        if not ok and demote_to_warn(n, rc, raw_out, require_map):   # WarnDemoteLaw：警告不擋，訊息仍列
            out[n].update(ok=True, warned=True, route="")
            continue
        hit = apply_waiver(n, raw_out, waivers) if not ok and waivers else None
        if hit:   # WAIVED：不擋但仍列出，理由進戳記
            out[n].update(ok=True, waived=True, waivers=hit, msg=msg, route="")
    waived = {n: v["waivers"] for n, v in out.items() if v.get("waived")}
    return {"dir": str(d), "vdir": str(vdir), "script": str(scr), "genre": genre, "gates": out, "waived": waived, "skipped": {n: v["skipped"] for n, v in out.items() if v.get("skipped")}, "warned": [k for k, v in out.items() if v.get("warned")], "waiver_rejected": waiver_bad,
            "fail": [k for k, v in out.items() if not v["ok"]], "facets": FC.summarize(out)}


def write_stamp(r: dict, full: bool) -> Path | None:
    """AuditStamp：完整審核結果寫 vN/work/audit-stamp.json（原子寫入）；非完整審核（--only／--skip）不寫，避免部分通過被當全過。"""
    if not full:
        return None
    import os
    import time
    w = Path(r["vdir"]) / "work"
    if not w.parent.is_dir():
        return None
    w.mkdir(exist_ok=True)
    p, tmp = w / "audit-stamp.json", w / ".audit-stamp.json.tmp"
    tmp.write_text(json.dumps({"pass": not r["fail"], "fail": r["fail"], "gates": sorted(r["gates"]), "gateset": gateset_hash(), "facets": {f: {"ok": v["ok"], "fail": v["fail"]} for f, v in (r.get("facets") or FC.summarize(r["gates"])).items()}, "profile": r.get("profile", "lesson"), "na": r.get("na", []),
                               "warned": r.get("warned", []), "waived": [{**w, "gate": n} for n, ws in r.get("waived", {}).items() for w in ws], "waiver_rejected": r.get("waiver_rejected", []),
                               "at_epoch": time.time(), "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return p


def write_prerender_stamp(r: dict) -> Path | None:
    """PreRenderAuditLaw：完整渲前預檢結果 → vN/work/prerender-stamp.json（佇列入口／runner 讀；不取代 audit-stamp）。"""
    import os
    import time
    w = Path(r["vdir"]) / "work"
    if not w.parent.is_dir():
        return None
    w.mkdir(exist_ok=True)
    p, tmp = w / "prerender-stamp.json", w / ".prerender-stamp.json.tmp"
    tmp.write_text(json.dumps({"pass": not r["fail"], "fail": r["fail"], "msgs": {n: r["gates"][n]["msg"] for n in r["fail"]},
                               "gates": sorted(r["gates"]), "gateset": gateset_hash(), "mode": "prerender", "warned": r.get("warned", []),
                               "at_epoch": time.time(), "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return p


def label(d) -> str:
    """表格列名：`…/slug/v3` → `slug/v3`，其餘取目錄名。"""
    p = Path(d)
    return f"{p.parent.name}/{p.name}" if re.fullmatch(r"v\d+", p.name) else p.name


def _cell(r: dict, n: str) -> str:
    if n not in r["gates"]:
        return "不適用（展示片）" if n in r.get("na", []) else "—"
    g = r["gates"][n]
    return ("⚠ WAIVED" if g.get("waived") else "✅") if g["ok"] else "❌"


def _facet_cell(fs: dict, f: str) -> str:
    return ("✅" if fs[f]["ok"] else "❌ " + "、".join(fs[f]["fail"])) if fs[f]["gates"] else "✅"


def print_report(res: list[dict], names: list[str]) -> None:
    """閘表＋五面向表＋不過／豁免／警告明細。"""
    print("| 片 | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
    for r in res:
        print(f"| {label(r['dir'])} | " + " | ".join(_cell(r, n) for n in names) + " |")
    print("\n| 片 | " + " | ".join(FC.FACETS) + " |\n|---|" + "---|" * len(FC.FACETS))   # 五面向總覽（舊閘表保留在上）
    for r in res:
        fs = r.get("facets") or FC.summarize(r["gates"])
        print(f"| {label(r['dir'])} | " + " | ".join(_facet_cell(fs, f) for f in FC.FACETS) + " |")
    for r in res:
        for n, ss in (r.get("skipped") or {}).items():   # 豁免必顯式列出（SKIP≠已驗）
            for x in ss:
                print(f"- {label(r['dir'])}｜{n} 豁免：{x}")
    for r in res:
        for n in r["fail"]:
            g = r["gates"][n]
            print(f"- {label(r['dir'])}｜{'／'.join(FC.facet_of(n, g['msg']))}｜{n}：{g['msg']} → 串 {g['route']}")
    for r in res:
        for n, ws in r.get("waived", {}).items():
            for w in ws:
                print(f"- {label(r['dir'])}｜{n}｜WAIVED {w['code']}：{w['reason']}（{w['verdict_ref']}｜by {w['by']}）")
        for n in r.get("warned", []):
            print(f"- {label(r['dir'])}｜{n}｜WARN（警告不擋）：{r['gates'][n]['msg']}")
        for b in r.get("waiver_rejected", []):
            print(f"- {label(r['dir'])}｜waiver 拒收：{b}")


def print_verdict(res: list[dict], tag: str = "AUDIT") -> None:
    """ChainFailReasonLaw（261130）：每片一行 {tag}_FAIL 片：閘 id＋原因首行（鏈 log 只 grep 這行即知為何不過，不必重跑）。"""
    for r in res:
        why = "；".join(f"{n} {((r['gates'][n]['msg'] or '').splitlines() or [''])[0][:160]}".rstrip() for n in r["fail"])
        print((f"{tag}_FAIL " + label(r["dir"]) + "：" + why) if r["fail"] else f"{tag}_PASS " + label(r["dir"]))


def print_prerender(res: list[dict]) -> None:
    print_verdict(res, "PRERENDER")


def audit_dir(d: Path, names: list[str], a) -> dict:
    """單片分流：渲前模式（展示片不適用）｜展示片 demo 組（補 Tech）｜教學／故事片。"""
    dv = demo_vdir(d)
    gates = [n for n in names if n in GATES]
    if a.prerender:
        if dv is not None:
            return {"dir": str(d), "vdir": str(dv), "script": "", "genre": "demo", "profile": "demo", "gates": {}, "na": list(GATES), "fail": []}
        import review_pack_gate as RPG   # ApprovalTickLaw：審過＝講稿＋formula＋圖，任一未勾／失效＝不准入渲染佇列
        ok, msgs = RPG.require_ticks(str(d))
        if not ok:
            return {"dir": str(d), "vdir": str(d), "script": "", "genre": "", "profile": "", "na": [],
                    "gates": {"Approval": {"ok": False, "msg": "／".join(x.strip() for x in msgs), "route": "使用者審過才勾：review_pack_gate.py approve"}},
                    "fail": ["Approval"]}
        return run_one(d, gates, prerender=True)
    if dv is None:
        return run_one(d, gates)
    return run_one(d, names + (["Tech"] if _want_tech(names, a) else []))


SCRIPT_GATES = ("Complete", "Pool", "Source", "Bilingual", "Barrier", "Depth", "Recall", "Stance", "Route", "Card", "Persona")   # 稿面閘（只看講稿＋來源）：交審用


def _production_version(d: Path) -> Path:
    vs = (p for p in d.glob("v*") if p.is_dir() and re.fullmatch(r"v\d+", p.name) and (p / "design").is_dir())
    return max(vs, key=lambda p: int(p.name[1:]), default=d)


def shadow_dir(d: Path, script: Path, root: Path) -> Path:
    """ScriptShadowLaw（261127 交審閘）：審稿包講稿 ≠ 成片 design/script.md 時，建影子製作目錄讓各閘讀新稿。
    影子＝root/{slug}/[vN/]：原目錄各子項 symlink（只留最新版本目錄），design/ 實建、script.md 換成審稿包講稿，work/ 空目錄（閘寫入不污染原片）。"""
    d = Path(d).resolve()
    sh = root / d.name
    sh.mkdir(parents=True)
    src = _production_version(d)
    for c in d.iterdir():
        if c.name in ("design", "work") or (re.fullmatch(r"v\d+", c.name) and c.is_dir()):
            continue
        (sh / c.name).symlink_to(c)
    tgt = sh / src.name if src != d else sh
    if src != d:
        tgt.mkdir()
        for c in src.iterdir():
            if c.name not in ("design", "work"):
                (tgt / c.name).symlink_to(c)
    (tgt / "work").mkdir(exist_ok=True)
    (tgt / "design").mkdir()
    for c in (src / "design").iterdir() if (src / "design").is_dir() else ():
        if c.name != "script.md":
            (tgt / "design" / c.name).symlink_to(c)
    from review_pack_gate import strip_rev   # PendingMarkLaw：交審稿面閘看乾淨稿（待審底色標記不進閘）
    (tgt / "design" / "script.md").write_text(strip_rev(Path(script).read_text(encoding="utf-8")), encoding="utf-8")
    return sh


def audit_script(d: Path, script: Path, names=None, *, current_artifacts=False) -> dict:
    """交審稿面閘：以 script（審稿包講稿）跑 SCRIPT_GATES，不寫任何戳記；回 run_one 結果（dir 改回原製作目錄）。"""
    import tempfile
    from review_pack_gate import submitted_unchanged

    with tempfile.TemporaryDirectory(prefix="audit-script-") as tmp:
        sh = shadow_dir(d, script, Path(tmp))
        artifacts = None
        if current_artifacts:
            import review_artifacts
            artifacts = review_artifacts.stage(_production_version(Path(d).resolve()), script_of(sh).parent.parent, script)
        r = run_one(sh, list(names or SCRIPT_GATES), script_mode=True, require_map=not submitted_unchanged(script),
                    current_artifacts=current_artifacts)
        r.update(dir=str(Path(d).resolve()), script=str(script), vdir="(shadow)")
        if artifacts is not None:
            r["artifacts"] = artifacts
        return r


def _want_tech(names: list[str], a) -> bool:
    return "Tech" not in names and "Tech" not in a.skip.split(",") and not a.only


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--only")
    ap.add_argument("--skip", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--prerender", action="store_true", help="渲前入佇列預檢（PreRenderAuditLaw）：只判不需成片的部分；寫 prerender-stamp，不寫 audit-stamp")
    ap.add_argument("--script", help="交審稿面閘：以此講稿（審稿包 review-*/script.md）代替成片 design/script.md，只跑 SCRIPT_GATES（可再 --only 縮），不寫戳記")
    ap.add_argument("--compare-script-artifacts", action="store_true", help="搭配 --script 唯讀比較既有判定與過期產物排除後的判定")
    a = ap.parse_args(argv)
    if a.compare_script_artifacts and not a.script:
        ap.error("--compare-script-artifacts 須搭配 --script")
    names = [n for n in (a.only.split(",") if a.only else GATES) if n not in a.skip.split(",")]
    dirs = [Path(d).resolve() for d in a.dirs]   # 相對路徑 `.` 的 name 會是空字串 → 套錯組別、寫錯戳記
    if a.script:
        sn = [n for n in names if n in SCRIPT_GATES] if a.only or a.skip else list(SCRIPT_GATES)
        # 交審判定排除過期舊片產物；比對模式的 existing 仍跑舊判定
        res = [audit_script(d, Path(a.script), sn, current_artifacts=not a.compare_script_artifacts) for d in dirs]
        if a.compare_script_artifacts:
            current = [audit_script(d, Path(a.script), sn, current_artifacts=True) for d in dirs]
            newly_blocked = [new["dir"] for old, new in zip(res, current) if not old["fail"] and new["fail"]]
            print(json.dumps({"checked": len(res), "newly_blocked": len(newly_blocked), "newly_blocked_dirs": newly_blocked,
                              "existing": res, "current": current}, ensure_ascii=False, indent=1))
            return 0
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            print_report(res, sn)
        return 1 if any(r["fail"] for r in res) else 0
    res = [audit_dir(d, names, a) for d in dirs]
    if any(r.get("profile") == "demo" for r in res) and _want_tech(names, a):
        names = names + ["Tech"]
    full = not a.only and not a.skip
    for r in res:
        if not a.prerender:
            write_stamp(r, full=full)
        elif full and r.get("profile") != "demo":
            write_prerender_stamp(r)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print_report(res, names)
        print_verdict(res, "PRERENDER" if a.prerender else "AUDIT")
    return 1 if any(r["fail"] for r in res) else 0

if __name__ == "__main__":
    sys.exit(main())
