#!/usr/bin/env python3
"""media_backup.py — 自製影音成品備份到 Google Drive（MediaBinaryLaw N3，261026）。預設 dry-run。
涵蓋 videos 成品＋audio 實體 content_provenance=self_made 的錄音（--entity video|audio|all，預設 all）。

影音二進位不進 git 後，自製成品唯一副本在本機 → 本腳本把成品上傳到
~/.ai-core/personas/fos/ledgers/media-backup.json 指定的 Drive 資料夾，成功後回寫主檔 frontmatter `backup:`。

挑檔規則（每支片）：
  1. content_provenance 為 self_made（舊 VIDEO.md 缺欄位者視為 self_made 並標註）
  2. `backup:` 已有值 → 略過（--force 重傳）
  3. 成品 = frontmatter `final:`（相對製作目錄）> out/ 下 mtime 最新的影片檔
  4. --include-sources：另備 src/ 下影音檔（外部提供、唯一副本者，例 demo-clip 原片）→ 回寫 `backup_source:`
  5. 一律上傳（主檔 `share_scope` 不再影響目的地，舊值忽略、不警告）：
     目的地＝drive-upload LayoutLaw 的 {頻道}/{片種} 目錄（config.layout_key 指向 drive-folders.json 登記；頻道／片種由
     drive_layout.classify 判定，發片帳本查無 → layout.fallback 0 - 實驗測試/短片 | micro）；上傳後跑 drive_layout.normalize 收斂日期目錄；
     drive-upload 套件不在 → stderr 警告並放 config.folder_id 根
  5b. SupersedeLaw：上傳前列同一 {頻道}/{片種} 目錄（含日期子目錄）；同主題
     （drive_upload.topic_of：去 .av1/.post 變體、版號、序號）已有更新／更完整版 → 不傳、`backup:` 指向現有檔；同名同 md5 → 不重傳；
     上傳後同主題舊版／變體一律移 Drive 垃圾桶（trash，可還原，非永久刪除），drive-upload 帳本同步記 trashed_at
  5c. --audit：只讀掃整棵備份樹，列出同一支影片多份（dry-run，不動雲端）
  6. BackupExclude（261026 i41）：主檔 `backup: false|skip|no|none|off` → 永不備份（失敗成品等；優先於 --force）
  6b. DeliveredLaw（261106 drive-upload SupersedeLaw；261122 CompressLaw）：成品已由 drive-upload 交付到 Drive（使用者層
     `config/drive-folders.ledger.json` uploaded[絕對路徑] 有 file_id 且未收回；drive-upload 現在交付的即壓縮版）→ 不另傳，
     `backup:` 直接回寫該雲端檔連結、`backup_encode:` 抄帳本 encode（避免同一成片在 Drive 出現兩份）
  7. BackupCompress（261026 i41；261122 CompressLaw：Drive 只放壓縮版、原檔只留 KC videos，檔名永不帶 .av1）：
     影片先轉 AV1 壓縮版到暫存再上傳，原檔不動、只傳壓縮版；轉碼包 resgate 租約（ffmpeg，VRAM 1500M）
     預設 av1_nvenc（p7 hq、10-bit、Opus 128k、mp4）；無 NVENC → libsvtav1 preset 6
     有 libvmaf 的 ffmpeg（config compress.vmaf_ffmpeg／env AI_CORE_FFMPEG_VMAF／系統 ffmpeg）→ cq 階梯由高到低，
     取第一個 VMAF mean≥95 且 p5≥90 者；無 libvmaf → 固定 cq 36（實測 VMAF≈97–98）
     壓縮版 ≥ 原檔 85% → 改傳原檔；音訊檔一律傳原檔（保留語音素材品質）；--no-compress 已廢除（261122，忽略並警告）
     回寫 `backup_encode:`（編碼器／cq／VMAF／大小）
  audio：audio/{domain}/references/*.md 中 content_provenance=self_made（須明寫，不推定）且 backup 空
         → 原檔＝frontmatter `resource:` > resources/{stem}.{音訊副檔名}（解析沿用 audio-contract/scripts/audio_entity.py）

usage: media_backup.py [--audit] [--apply] [--entity video|audio|all] [--only SLUG ...] [--include-sources] [--force] [--json]
       media_backup.py compress SRC --out-dir DIR [--json]   單檔壓縮（drive-upload layout.compressor 呼叫）→ JSON {path, note, encode, compressed}
  dry-run 不需 gws 授權；--apply 先檢查授權（exit 2＝需 `gws auth login`）。
上傳指令（gws 0.22.5 實查 `gws schema drive.files.create`）：
  gws drive files create --params '{"fields":"id,name,size,webViewLink","supportsAllDrives":true}' \\
      --json '{"name":"<slug>__<file>","parents":["<folder_id>"]}' --upload <path>
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve().parent
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub

_VC = next((d / "scripts" for d in _xpkg_dirs("videos-contract", HERE.parents[2])   # videos-contract 屬 core-video 包
            if (d / "scripts" / "video_paths.py").is_file()), None)
if not _VC:
    print("XPKG_MISSING: videos-contract/scripts/video_paths.py（core-video 未安裝 → /formula-os-deploy）", file=sys.stderr)
    sys.exit(3)
sys.path.insert(0, str(_VC))
import video_paths as vp  # noqa: E402
import video_title as vt  # noqa: E402  TitleNameLaw（i145）：Drive 名＝{yyMMdd} - {中} | {英}.mp4


_AC = next((d / "scripts" for d in _xpkg_dirs("audio-contract", HERE.parents[2])   # i68 R1：audio-contract 屬 core-audio 包
            if (d / "scripts" / "audio_entity.py").is_file()), None)
if _AC:
    sys.path.insert(0, str(_AC))
try:
    import audio_entity as ae  # noqa: E402
except ImportError:  # audio-contract 未安裝 → 只備 videos（非靜默：stderr 記 XPKG_MISSING）
    print("XPKG_MISSING: audio-contract/scripts/audio_entity.py（core-audio 未安裝）→ 本次只備份 videos", file=sys.stderr)
    ae = None

import media_backup_drive as mbd  # noqa: E402
from media_backup_drive import DL, DU, _json, audit, dedup_plan, dest_of, list_tree, md5_of  # noqa: E402,F401

MEDIA = (".mp4", ".mov", ".mkv", ".webm", ".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg",
         ".opus", ".wma", ".aiff", ".aif", ".amr")
VIDEO = (".mp4", ".mov", ".mkv", ".webm")
NO_BACKUP = ("false", "no", "skip", "none", "off")
TEMP_RE = re.compile(r"(?:^|[-_. ])(?:voice-sample|sample|test|draft|preview|trial|tmp|試聽|測試|草稿|樣本)(?=$|[-_. \d])", re.I)  # 同 drive-upload
# BackupCompress 預設（i41 實測：樣片 A 20s 25.7Mbps→NVENC cq38 8.4M VMAF 96.9；樣片 B 17.5s→cq34 5.1M VMAF 97.4）
COMPRESS = {"ladder": [40, 37, 34, 30], "fixed_cq": 36, "min_vmaf": 95.0, "min_p5": 90.0,
            "keep_ratio": 0.85, "audio_bitrate": "128k", "vmaf_subsample": 5, "vmaf_ffmpeg": ""}


def delivered(path: Path):
    """drive-upload 已交付（帳本有 file_id、未收回）→ 帳本條目；否則 None。只讀帳本（資料契約），不 import 他包。"""
    try:
        led = json.loads(_aic_cfg("drive-folders.ledger.json", vp.ai_core()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    e = (led.get("uploaded") or {}).get(str(Path(path).resolve())) or {}
    return e if e.get("file_id") and not e.get("trashed_at") else None


def gpu_lease():
    """轉碼租約（ResourceAdmissionLaw）：ffmpeg 類、VRAM 申報 1500M；resgate 不在 → shim 自退序列鎖。"""
    from resgate_client import lease
    return lease("ffmpeg", vram="1500M", cpu=4, quiet=True)


def compress_file(src: Path, out_dir: Path, cfg=None):
    """CompressLaw 單檔：→ {path, note, encode, compressed}；不划算／失敗／無編碼器 → path＝原檔、compressed False。"""
    cc = ccfg(cfg or {})
    enc = pick_encoder()
    if not enc:
        why = "無 AV1 編碼器，傳原檔"
        return {"path": str(src), "note": why, "encode": why, "compressed": False}
    out_dir.mkdir(parents=True, exist_ok=True)
    with gpu_lease():
        path, note = compress(src, out_dir, cc, enc)
    return {"path": str(path), "note": note, "encode": note, "compressed": Path(path) != src}


def cmd_compress(argv):
    if not argv or "--out-dir" not in argv:
        print("usage: media_backup.py compress SRC --out-dir DIR [--json]", file=sys.stderr)
        return 2
    src = Path(argv[0])
    if not src.is_file():
        print(f"檔案不存在：{src}", file=sys.stderr)
        return 2
    try:
        cfg = load_cfg()
    except Exception:  # noqa: BLE001  config 缺 → 用預設壓縮參數
        cfg = {}
    res = compress_file(src, Path(argv[argv.index("--out-dir") + 1]), cfg)
    print(json.dumps(res, ensure_ascii=False) if "--json" in argv else f"{res['path']}\t{res['note']}")
    return 0


def excluded(meta):
    return (meta.get("backup") or "").lower() in NO_BACKUP


def ccfg(cfg):
    return {**COMPRESS, **(cfg.get("compress") or {})}


def has(ff, kind, name):
    r = subprocess.run([ff, "-hide_banner", f"-{kind}"], capture_output=True, text=True)
    return re.search(rf"\b{name}\b", r.stdout) is not None


def pick_encoder():
    """av1_nvenc 實際可用（驅動／GPU）才選，否則 libsvtav1。"""
    if has("ffmpeg", "encoders", "av1_nvenc"):
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.1", "-c:v", "av1_nvenc",
                            "-f", "null", "-"], capture_output=True, text=True)
        if r.returncode == 0:
            return "av1_nvenc"
    return "libsvtav1" if has("ffmpeg", "encoders", "libsvtav1") else ""


def vmaf_ffmpeg(cc):
    for ff in (cc.get("vmaf_ffmpeg"), os.environ.get("AI_CORE_FFMPEG_VMAF"), "ffmpeg"):
        if ff and shutil.which(ff) and has(ff, "filters", "libvmaf"):
            return ff
    return ""


def vargs(enc, q):
    if enc == "av1_nvenc":
        return ["-c:v", "av1_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", str(q), "-b:v", "0",
                "-multipass", "fullres", "-spatial-aq", "1", "-temporal-aq", "1", "-pix_fmt", "p010le"]
    # libsvtav1：cq 階梯對到 crf（同數字 SVT 畫質較高，+4 對齊 i41 曲線）
    return ["-c:v", "libsvtav1", "-preset", "6", "-crf", str(min(q + 4, 63)), "-pix_fmt", "yuv420p10le"]


def vmaf(ff, dist: Path, ref: Path, sub):
    """以影格序號對齊（setpts=N；部分成品時間戳非等距，用 PTS 對齊會錯位）→ (mean, p5)。"""
    log = dist.with_suffix(".vmaf.json")
    lav = (f"[0:v]settb=1/30,setpts=N[d];[1:v]settb=1/30,setpts=N[r];"
           f"[d][r]libvmaf=n_threads={os.cpu_count() or 4}:n_subsample={sub}:log_fmt=json:log_path={log}")
    r = subprocess.run([ff, "-v", "error", "-i", str(dist), "-i", str(ref), "-lavfi", lav, "-f", "null", "-"],
                       capture_output=True, text=True)
    if r.returncode:
        return None
    j = json.loads(log.read_text())
    v = sorted(f["metrics"]["vmaf"] for f in j["frames"])
    return j["pooled_metrics"]["vmaf"]["mean"], v[len(v) // 20]


def compress(src: Path, tmp: Path, cc, enc):
    """影片 → AV1 壓縮版（暫存）。回 (上傳路徑, 說明)；不划算／失敗回原檔。"""
    out = tmp / (src.stem + ".av1.mp4")
    ff = vmaf_ffmpeg(cc)
    ladder = cc["ladder"] if ff else [cc["fixed_cq"]]
    note = ""
    for q in ladder:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
                            *vargs(enc, q), "-c:a", "libopus", "-b:a", cc["audio_bitrate"],
                            "-movflags", "+faststart", str(out)], capture_output=True, text=True)
        if r.returncode:
            return src, f"轉碼失敗改傳原檔：{r.stderr.strip()[-200:]}"
        note = f"{enc} q{q}"
        if not ff:
            note += "（無 libvmaf，固定 cq）"
            break
        m = vmaf(ff, out, src, cc["vmaf_subsample"])
        if m is None:
            note += "（VMAF 量測失敗）"
            break
        note += f" VMAF {m[0]:.1f}／p5 {m[1]:.1f}"
        if m[0] >= cc["min_vmaf"] and m[1] >= cc["min_p5"]:
            break
    a, b = src.stat().st_size, out.stat().st_size
    if b >= a * cc["keep_ratio"]:
        return src, f"{note}；壓縮版 {b/1048576:.1f}M 省不到 {1-cc['keep_ratio']:.0%}，改傳原檔"
    return out, f"{note} {a/1048576:.1f}M→{b/1048576:.1f}M"


def load_cfg():
    p = _aic_cfg("media-backup.json", vp.ai_core())
    cfg = json.loads(p.read_text(encoding="utf-8"))
    if not cfg.get("folder_id"):
        sys.exit(f"{p} 缺 folder_id")
    return cfg


def fm(md: Path):
    s = md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", s, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        k = re.match(r"^([\w-]+)\s*:\s*(.*?)\s*(#.*)?$", line)
        if k:
            out[k.group(1)] = k.group(2).strip().strip("\"'")
    return out


def set_fm(md: Path, key: str, val: str):
    s = md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", s, re.S)
    if not m:
        return False
    block = m.group(1)
    if re.search(rf"^{key}\s*:", block, re.M):
        nb = re.sub(rf"^{key}\s*:.*$", f"{key}: {val}", block, count=1, flags=re.M)
    else:
        nb = block + f"\n{key}: {val}"
    md.write_text(s.replace(f"---\n{block}\n---\n", f"---\n{nb}\n---\n", 1), encoding="utf-8")
    return True


def pick(v, meta, include_sources):
    work = Path(v.work)
    items = []
    final = meta.get("final")
    if final and (work / final).is_file():
        items.append(("final", work / final))
    else:
        # SupersedeLaw（261106）：主檔 {slug}.ext ≻ 非暫時件且無 .av1／.post 等變體標籤 ≻ 其餘；同級取最新
        outs = sorted((p for p in (work / "out").glob("*") if p.suffix.lower() in VIDEO and p.is_file()),
                      key=lambda p: (p.stem == v.slug, "." not in p.stem and not TEMP_RE.search(p.stem),
                                     p.stat().st_mtime), reverse=True)
        if outs:
            items.append(("final", outs[0]))
    if include_sources:
        for p in sorted((work / "src").glob("*")):
            if p.suffix.lower() in MEDIA and p.is_file():
                items.append(("source", p))
    return items


def gws_ok():
    r = subprocess.run(["gws", "drive", "files", "list", "--params", '{"pageSize":1,"fields":"files(id)"}'],
                       capture_output=True, text=True, env=mbd.gws_env())
    return r.returncode == 0 and '"error"' not in r.stdout


def upload(cfg, path: Path, name: str, folder_id: str):
    params = json.dumps({"fields": "id,name,size,webViewLink", "supportsAllDrives": True})
    body = json.dumps({"name": name, "parents": [folder_id]}, ensure_ascii=False)
    r = subprocess.run(["gws", "drive", "files", "create", "--params", params, "--json", body,
                        "--upload", path.name], capture_output=True, text=True,
                       cwd=str(path.parent), env=mbd.gws_env())  # gws 只收 cwd 內路徑（暫存壓縮檔在 /tmp）
    j = _json(r.stdout)
    if r.returncode or "error" in j or "id" not in j:
        raise RuntimeError((j.get("error") or {}).get("message") or r.stderr.strip()[:300])
    return j["id"]
# 註：gws --upload 為 multipart 單請求；>1GB若逾時失敗，改用 Drive 網頁手動上傳後把連結填回 backup:


def upload_one(x, cfg, cc, enc, lay, tmp):
    """單檔：壓縮→去重（SupersedeLaw）→上傳→trash 舊版→收斂目錄→回寫主檔。→ 0｜1（失敗）。"""
    rc = 0
    path, name, note = Path(x["path"]), x["name"], ""
    if x["compress"]:   # CompressLaw：Drive 名不變（TitleName 或工作檔名），永不加 .av1
        with gpu_lease():
            path, note = compress(path, tmp, cc, enc)
        print(f"  ENC  {x['slug']}：{note}")
    dd = {"skip": None, "trash": []}
    try:
        if DU and lay:
            dd = dedup_plan(list_tree(x["folder"]), name, md5_of(path))
        if dd["skip"]:
            fid = dd["skip"]["id"]
            print(f"  SKIP {name}：雲端已有同主題最新版 {dd['skip']['name']}，不重傳")
        else:
            fid = upload(cfg, path, name, x["folder"])
    except (RuntimeError, OSError) as e:
        print(f"  FAIL {name}：{e}")
        return 1
    finally:
        if path.parent == tmp:
            path.unlink(missing_ok=True)
    gone = []
    for old in dd["trash"]:  # SupersedeLaw：舊版／變體只 trash，可還原
        try:
            DL.gws_trash(old["id"], twins=[fid], superseded_by=fid)   # SecondCopyLaw：新版讀回或另有相同一份才收
            gone.append(old)
            print(f"  TRASH {old['name']}（被 {name} 取代，可從垃圾桶還原）")
        except DL.NoSecondCopy as e:
            print(f"  HOLD {old['name']}：留在雲端（{e}）")
        except RuntimeError as e:
            print(f"  FAIL trash {old['name']}：{e}")
            rc = 1
    if gone:
        mbd.mark_ledger_trashed(vp.ai_core(), {o["id"] for o in gone}, name)
    if DL and lay:
        try:
            for a_ in DL.normalize(lay):
                print(f"  LAYOUT {a_}")
        except Exception as e:  # noqa: BLE001
            print(f"  WARN normalize 失敗：{e}")
    key = "backup" if x["kind"] == "final" else "backup_source"
    link = cfg["link_pattern"].format(id=fid)
    set_fm(Path(x["md"]), key, link)
    if note:
        set_fm(Path(x["md"]), key + "_encode", f'"{note}"')
    print(f"  OK   {name} → {link}")
    return rc


def _video_plan(cfg, lay, ent, only, force, inc_src, create, plan, skipped, linked):
    """主檔掃描（影片）：skipped／linked／plan 就地累加。"""
    for v in (vp.iter_videos() if ent in ("video", "all") else []):
        if only and v.slug not in only:
            continue
        meta = fm(Path(v.md))
        prov = meta.get("content_provenance") or "self_made?"
        if prov.startswith("external"):
            skipped.append((v.slug, f"content_provenance={prov}（外部內容靠 source_url 重抓，不備份）"))
            continue
        if excluded(meta):
            skipped.append((v.slug, f"backup: {meta['backup']}（排除，不備份）"))
            continue
        if meta.get("backup") and not force:
            skipped.append((v.slug, f"已備份 {meta['backup']}"))
            continue
        items = pick(v, meta, inc_src)
        if not items:
            skipped.append((v.slug, "尚無成品（out/ 無影片檔）"))
            continue
        for kind, p in items:
            de = delivered(p) if kind == "final" else None
            if de:
                linked.append({"slug": v.slug, "md": v.md, "path": str(p), "link": cfg["link_pattern"].format(id=de["file_id"]),
                               "encode": de.get("encode") or "drive-upload 交付（帳本未記 encode＝舊原檔，待 migrate 壓縮）"})
                continue
            fo, dest = dest_of(cfg, lay, p, create=create)
            tname = vt.drive_name_for(v.slug, ".mp4" if p.suffix.lower() in VIDEO else p.suffix.lower(),
                                      root=vp.ai_core()) if kind == "final" else None
            if kind == "final" and not tname:
                print("⚠ %s 缺 title_zh／title_en（TitleGate 債）→ 暫用工作檔名上傳" % v.slug, file=sys.stderr)
            plan.append({"slug": v.slug, "kind": kind, "titled": bool(tname), "md": v.md, "path": str(p), "folder": fo, "dest": dest,
                         "size": p.stat().st_size,
                         # 檔名已以 slug 開頭就不重複加前綴
                         "name": tname or (p.name if p.name.startswith(v.slug) else cfg["name_pattern"].format(slug=v.slug, filename=p.name)),
                         "provenance": prov})


def _audio_plan(cfg, lay, ent, only, force, create, plan, skipped):
    """audio 實體（self_made 須明寫）：skipped／plan 就地累加。"""
    abase = vp.ai_core() / "audio"
    if not (ent in ("audio", "all") and ae and abase.is_dir()):
        return
    for md in sorted(abase.glob("*/references/*.md")):
        if vp.is_reserved(md.parent.parent.name) or (only and md.stem not in only):
            continue
        meta = fm(md)
        if meta.get("content_provenance") != "self_made":
            continue  # 外部音訊靠 source_url；未標 provenance 不推定
        if excluded(meta):
            skipped.append((f"audio:{md.stem}", f"backup: {meta['backup']}（排除，不備份）"))
            continue
        if meta.get("backup") and not force:
            skipped.append((f"audio:{md.stem}", f"已備份 {meta['backup']}"))
            continue
        res = ae._resource_of(md, ae.read_frontmatter(md))
        if not res or not res.is_file():
            skipped.append((f"audio:{md.stem}", "本機無原檔（resource_status≠local？）"))
            continue
        fo, dest = dest_of(cfg, lay, res, create=create)
        plan.append({"slug": f"audio:{md.stem}", "kind": "final", "md": str(md), "path": str(res),
                     "folder": fo, "dest": dest,
                     "size": res.stat().st_size,
                     "name": res.name if res.name.startswith(md.stem) else f"{md.stem}__{res.name}",
                     "provenance": "self_made"})


def _print_plan(cfg, apply, plan, skipped, linked, cc, enc, vf):
    total = sum(x["size"] for x in plan)
    print(f"=== media_backup ({'APPLY' if apply else 'dry-run'}) → {cfg['provider']} {cfg['account']} {cfg['folder_url']}")
    for x in plan:
        print(f"  [{x['kind']:<6}] {x['slug']:<42} {x['size']/1048576:8.1f}M  {Path(x['path']).name}  → {x['dest']}/{x['name']}"
              + ("  ⚠ 舊主檔缺 content_provenance，視為 self_made" if x["provenance"] == "self_made?" else "")
              + ("" if x["compress"] else "  （原檔）"))
    how = (f"VMAF 階梯 q {'/'.join(map(str, cc['ladder']))}，取首個 mean≥{cc['min_vmaf']:g}＆p5≥{cc['min_p5']:g}"
           if vf else f"無 libvmaf，固定 q {cc['fixed_cq']}")
    print(f"  合計 {len(plan)} 檔 原檔 {total/1048576:.1f}M"
          + (f"；影片先轉 {enc} 壓縮版（{how}），只傳壓縮版"
             if enc else "；⚠ 無 AV1 編碼器，傳原檔"))
    for s, why in skipped:
        print(f"  略過 {s}：{why}")
    for x in linked:
        print(f"  沿用 {x['slug']}：drive-upload 已交付 {Path(x['path']).name} → {x['link']}（不另傳；{x['encode']}）")


def _apply_plan(cfg, plan, linked, cc, enc, lay):
    if not gws_ok():
        print("ERROR：gws 授權失效（401／invalid_grant）→ 請先執行 `gws auth login`（Drive 選完整讀寫，非 readonly），再重跑 --apply",
              file=sys.stderr)
        return 2
    rc = 0
    for x in linked:
        set_fm(Path(x["md"]), "backup", x["link"])
        set_fm(Path(x["md"]), "backup_encode", json.dumps("drive-upload 交付（DeliveredLaw）：" + x["encode"], ensure_ascii=False))
        print(f"  LINK {x['slug']} → {x['link']}")
    tmp = Path(tempfile.mkdtemp(prefix="media-backup-"))
    try:
        for x in plan:
            rc |= upload_one(x, cfg, cc, enc, lay, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return rc


def main(argv):
    if argv and argv[0] == "compress":
        return cmd_compress(argv[1:])
    apply, force = "--apply" in argv, "--force" in argv
    inc_src, as_json = "--include-sources" in argv, "--json" in argv
    if "--no-compress" in argv:
        print("WARN：--no-compress 已廢除（CompressLaw 261122：Drive 只放壓縮版），照常壓縮", file=sys.stderr)
    if "--audit" in argv:
        return mbd.run_audit(load_cfg())
    only = [o for o in (argv[argv.index("--only") + 1:] if "--only" in argv else []) if not o.startswith("--")]
    ent = argv[argv.index("--entity") + 1] if "--entity" in argv else "all"
    if ent not in ("video", "audio", "all"):
        print("--entity 須為 video|audio|all", file=sys.stderr)
        return 2
    cfg = load_cfg()
    lay = mbd.layout_of(cfg, vp.ai_core())
    plan, skipped, linked = [], [], []
    _video_plan(cfg, lay, ent, only, force, inc_src, apply, plan, skipped, linked)
    _audio_plan(cfg, lay, ent, only, force, apply, plan, skipped)
    cc = ccfg(cfg)
    enc = pick_encoder() if any(Path(x["path"]).suffix.lower() in VIDEO for x in plan) else ""
    for x in plan:
        x["compress"] = bool(enc) and Path(x["path"]).suffix.lower() in VIDEO
    vf = vmaf_ffmpeg(cc) if enc else ""
    if as_json and not apply:
        print(json.dumps({"folder": cfg["folder_url"], "encoder": enc, "vmaf_ffmpeg": vf, "plan": plan,
                          "skipped": skipped, "linked": linked}, ensure_ascii=False, indent=2))
        return 0
    _print_plan(cfg, apply, plan, skipped, linked, cc, enc, vf)
    if not apply:
        print("  （dry-run；--apply 才上傳並回寫 backup:）")
        return 0
    return _apply_plan(cfg, plan, linked, cc, enc, lay)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
