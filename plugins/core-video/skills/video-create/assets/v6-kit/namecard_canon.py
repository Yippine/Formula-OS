"""NameCardCanon：名稱卡字樣固定為歷來字樣，只有使用者明說才改，AI 不得自行改名。
room-kit／v6-kit 預設值與 video-audit IntegrityGate／DemoGate 共用本檔（單一正本）。
正本字樣來源：主持人＝使用者層 creator-profile.md「角色預設（cast）」表 `host` 列的介紹卡（含個人名，不寫進發布包）；
UU 固定「AI 寵物 大 UU／BIG UU · AI PET」。讀不到主持人列＝該角色略過核對（不猜）；環境變數 NAMECARD_PROFILE 可指定 profile 路徑（測試用）。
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


PET = ['AI 寵物 大 UU', 'BIG UU · AI PET']
_ZH = re.compile(r'[㐀-鿿]')


def profile_path():
    if os.environ.get('NAMECARD_PROFILE'):
        return Path(os.environ['NAMECARD_PROFILE'])
    ul = os.environ.get('SESSION_VIEWS_AI_CORE') or os.environ.get('AI_CORE_USER_DIR')
    return _aic_cfg('creator-profile.md', ul or None, user=True)


def _host():
    try:
        for line in profile_path().read_text(encoding='utf-8').splitlines():
            cells = [c.strip() for c in line.split('|')]
            if len(cells) > 3 and cells[1].startswith('`host`'):
                card = re.split(r'[（(]', cells[2])[0]
                a, _, b = card.partition('／')
                if a.strip() and b.strip():
                    return [a.strip(), b.strip()]
    except OSError:
        pass
    return None


def canon():
    h = _host()
    c = {'pet': list(PET)}
    if h:
        c['host'] = h
    return c


def split_zh_en(card):
    """[a, b]（任意順序）→ (中, 英)。"""
    a, b = (list(card) + ['', ''])[:2]
    return (a, b) if _ZH.search(a or '') else (b, a)


def card_errors(card, roles=('host', 'pet')):
    """card＝{role: [中, 英]}；與正本不同（忽略順序與首尾空白）→ 錯誤訊息清單。缺角色／讀不到正本不報。"""
    errs, cn = [], canon()
    for r in roles:
        c = (card or {}).get(r)
        if not c or r not in cn:
            continue
        got = tuple(x.strip() for x in split_zh_en(c))
        want = tuple(x.strip() for x in split_zh_en(cn[r]))
        if got != want:
            errs.append(f'NameCardCanon：{r} 名稱卡字樣「{got[0]}／{got[1]}」≠ 歷來字樣「{want[0]}／{want[1]}」（只有使用者明說才改）')
    return errs


def resolve(card=None, override_by_user=''):
    """card 缺 → 正本預設；有給且不同 → 須帶 override_by_user（使用者原話）否則 ValueError。"""
    if not card:
        return canon()
    errs = card_errors(card)
    if errs and not (override_by_user or '').strip():
        raise ValueError('；'.join(errs) + '。若使用者明說要改，namecard 加 "override_by_user": "<使用者原話>"')
    return card
