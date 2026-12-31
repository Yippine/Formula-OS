#!/usr/bin/env python3
"""video_channels.py — 影片頻道清單單一入口（videos-contract）。

FOS 只內建通用頻道；個人頻道寫在使用者層 creator-profile 的 yaml 區塊 `video_channels`，程式與規則檔不寫死任何個人頻道：
  video_channels:
    photo-log: {zh: 相簿, image: true, dir: false}
    look-clip: {zh: 造型, image: true, serial_type: look-clip, serial_name: false}
欄位：zh 顯示名（必填）｜image 圖片池頻道（不算教學片）｜dir 有自己的影片目錄（預設 true）｜serial_type 整個頻道共用一條序號（缺＝依片種）｜
     serial_name false＝檔名不出正式序號（只帶發片序）
沒有 creator-profile 或沒有這個區塊 → 只有內建頻道；區塊寫壞 → ChannelConfigError（不可當成沒有，否則個人頻道的片會被歸錯）。
env CREATOR_PROFILE 指定設定檔（測試用）。
"""
import os
import re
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


BUILTIN = {"ai-brain": {"zh": "AI 大腦"}, "mind-science": {"zh": "心靈科學"}}
EXPERIMENT = "experiment"
EXPERIMENT_ZH = "實驗測試"
FIELDS = {"zh": str, "image": bool, "dir": bool, "serial_type": str, "serial_name": bool}
KEY_RE = re.compile(r"^[a-z][a-z0-9-]*$")
BLOCK_RE = re.compile(r"^```yaml[ \t]*\n(video_channels:.*?)^```", re.S | re.M)


class ChannelConfigError(RuntimeError):
    """creator-profile 的 video_channels 寫壞：頻道清單不完整，不可當成沒有個人頻道。"""


def profile_path():
    env = os.environ.get("CREATOR_PROFILE")
    return Path(env) if env else _aic_cfg("creator-profile.md", os.environ.get("AI_CORE_USER_DIR") or None, user=True)


def publish_prefs_path(root=None):
    """上架、下一部與看板共用的非機密發布偏好路徑。"""
    return _aic_cfg("youtube-publish.yaml", root or os.environ.get("AICORE_HOME"))


def publish_channels(root=None):
    """讀發布偏好的 channels 區塊，供首部片判定用；形狀不對 → ValueError（說明是哪一欄）。"""
    from yaml_fast import load_file
    path = publish_prefs_path(root)
    doc = (load_file(path) or {}) if path.is_file() else {}
    if not isinstance(doc, dict):
        raise ValueError("youtube-publish.yaml 最外層須為「欄位: 值」")
    chans = doc.get("channels") or {}
    if not isinstance(chans, dict):
        raise ValueError("channels 須為 {頻道代號: 欄位}")
    for k, v in chans.items():
        if v is not None and not isinstance(v, dict):
            raise ValueError("channels.%s 須為一組欄位，現在是 %r" % (k, v))
        first = (v or {}).get("first_video")
        if first is not None and not isinstance(first, str):
            raise ValueError("channels.%s.first_video 須為一部片的代號，現在是 %r" % (k, first))
    return chans


def publish_channels_or_warn(root=None):
    """唯讀畫面（看板、下一部）用：→ (channels, 警告|None)；讀不出來只警告，排程與上架端照樣擋。"""
    import yaml
    try:
        return publish_channels(root), None
    except (OSError, ValueError, yaml.YAMLError) as e:
        return {}, "youtube-publish.yaml 讀不出來，「等首部片公開」未標示：%s" % (str(e).splitlines() or [type(e).__name__])[0]


def load(path=None):
    """→ {代號: 欄位}（個人頻道，照設定檔順序）；寫壞 → ChannelConfigError。"""
    p = Path(path) if path else profile_path()
    if not p.is_file():
        return {}
    text = p.read_text(encoding="utf-8")
    if not re.search(r"^video_channels:", text, re.M):
        return {}
    bad = lambda why: ChannelConfigError("creator-profile 的 video_channels %s：%s" % (why, p))  # noqa: E731
    m = BLOCK_RE.search(text)
    if not m:
        raise bad("須單獨放在一個 ```yaml 區塊")
    import yaml
    try:
        d = (yaml.safe_load(m.group(1)) or {}).get("video_channels")
    except yaml.YAMLError as e:
        raise bad("不是合法 yaml（%s）" % str(e).splitlines()[0])
    if d is None:
        return {}
    if not isinstance(d, dict):
        raise bad("須為 {代號: 欄位}")
    for k, v in d.items():
        if not KEY_RE.match(str(k)) or k in BUILTIN or k == EXPERIMENT:
            raise bad("代號 %r 不合格（小寫英文、數字、連字號，且不可與內建頻道同名）" % k)
        if not isinstance(v, dict) or not v.get("zh"):
            raise bad("的 %s 缺 zh" % k)
        for f, x in v.items():
            if f not in FIELDS or not isinstance(x, FIELDS[f]):
                raise bad("的 %s.%s 不合格（欄位：%s）" % (k, f, "、".join(FIELDS)))
    return d


PERSONAL = load()
ALL = dict(BUILTIN, **PERSONAL)
SLATE = tuple(ALL)                                                             # 帳本可登記的頻道
IMAGE = tuple(k for k, v in PERSONAL.items() if v.get("image"))                # 圖片池頻道
DIRS = tuple(k for k, v in ALL.items() if v.get("dir", True)) + (EXPERIMENT,)  # 有影片目錄的頻道
ZH = {k: v["zh"] for k, v in ALL.items()}
SERIAL_TYPE = {k: v["serial_type"] for k, v in PERSONAL.items() if v.get("serial_type")}
NO_SERIAL_NAME = tuple(k for k, v in PERSONAL.items() if v.get("serial_name") is False)


def lanes(per_week_image=0):
    """個人頻道的預設水道（旁支、不計日更）。"""
    out = {}
    for k in PERSONAL:
        for g in (("image",) if k in IMAGE else ("lesson", "story")):
            out["%s/%s" % (k, g)] = {"per_week": per_week_image if g == "image" else 0}
    return out
