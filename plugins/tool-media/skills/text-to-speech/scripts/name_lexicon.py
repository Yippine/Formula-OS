"""name_lexicon.py — NameReadingLaw 專名讀音載入（包內通用範例 ⊕ 使用者層設定，後者覆寫）。
使用者層：環境變數 NAME_PRONUNCIATION_FILE ≻ ~/.ai-core/personas/{使用者}/ledgers/name-pronunciation.json（格式 {"lexicon": {"Alex": "Al-ex"}}）。
讀不到／格式錯＝視為空，不報錯（退化為不換讀音）。"""
import json, os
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


PKG_FILE = Path(__file__).resolve().parents[1] / "references" / "name-pronunciation.json"


def user_file() -> Path:
    env = os.environ.get("NAME_PRONUNCIATION_FILE")
    return Path(env).expanduser() if env else _aic_cfg("name-pronunciation.json", user=True)


def _read(p: Path) -> dict:
    try:
        lex = json.loads(p.read_text(encoding="utf-8")).get("lexicon", {})
        return {str(k): str(v) for k, v in lex.items()} if isinstance(lex, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def load_lexicon() -> list[tuple[str, str]]:
    d = _read(PKG_FILE)
    d.update(_read(user_file()))
    return list(d.items())


def host_names() -> list[str]:
    """使用者層詞表內的名字（主持人／專名），供 hook 偵測自我介紹用。"""
    return [k for k, _ in load_lexicon()]
