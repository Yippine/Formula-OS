"""persona_cards_paths（persona_paths 的輔助模組，不掛事件）：中心卡檔與目標帳本在各資料根下的實體佈局。

定義：卡檔名、舊檔名、帳本檔名與所在目錄的唯一組字處；只算路徑與名稱，不寫檔。
規則：新檔優先、舊檔退回讀；系統中心卡檔無後綴。
架構：persona_paths import 本檔並沿用原名對外，既有呼叫端不用改；test=tests/test_i68_xpkg_config.py。
流程：δ = hub id → 檔名｜資料根 → 目錄與實體路徑。
"""
import re
from pathlib import Path

DEFAULT_HUB = "personal"            # SESSION.md `hub: true` ≡ personal（r01 §二 Compat）
# HubCardsRenameLaw：卡檔 session-cards-{hub}.yaml → hub-cards-{hub}.yaml；
# 過渡期新舊雙讀（新檔優先、舊檔退回），遷移＝hub_ledger.py migrate-cards --apply；系統預設 hub＝hub-cards.yaml（無後綴）
HUB_CARDS_PREFIX = "hub-cards"
LEGACY_CARDS_PREFIX = "session-cards"        # 舊檔名（只供退回讀；遷移後下一版刪）
SYSTEM_HUB = "hub"                           # 系統預設 hub id（孤兒卡落點；不可刪改名）
HUB_CARDS_RE = re.compile(r"^(?:hub|session)-cards-([a-z0-9][a-z0-9_-]*)\.yaml$")
HUB_MONITOR_FMT = "hub-monitor-%s.json"


def hub_cards_dir(root) -> Path:
    return Path(root) / "sessions"


def hub_cards_name(hub) -> str:
    """卡檔名：系統 hub → hub-cards.yaml；使用者 hub → hub-cards-{hub}.yaml。"""
    return "%s.yaml" % HUB_CARDS_PREFIX if hub == SYSTEM_HUB else "%s-%s.yaml" % (HUB_CARDS_PREFIX, hub)


def hub_cards_legacy_name(hub) -> str:
    """舊卡檔名 session-cards-{hub}.yaml（過渡退回讀）。"""
    return "%s-%s.yaml" % (LEGACY_CARDS_PREFIX, hub)


PERSONA_CARDS_NAMES = ("hub-cards.yaml", "session-cards.yaml")   # 人格帳本新址檔名（新 ≻ 舊）


def hub_cards_new_path(root, hub) -> Path:
    """新址：中心人格的 hub-cards 帳本實例（舊名 session-cards.yaml 存在且新名不在 → 回舊名）。"""
    d = Path(root) / "personas" / ("hub-%s" % hub) / "ledgers"
    new, old = d / PERSONA_CARDS_NAMES[0], d / PERSONA_CARDS_NAMES[1]
    return old if (old.is_file() and not new.is_file()) else new


def system_hub_cards_path(root) -> Path:
    """系統預設 hub 卡檔 sessions/hub-cards.yaml（孤兒卡；不進使用者 hub 聚合）。"""
    return hub_cards_dir(root) / hub_cards_name(SYSTEM_HUB)


def hub_monitor_paths(root, hub, *, cards_path) -> tuple[Path, Path]:
    """中心目標帳本的卡檔旁位置與 sessions 舊址。"""
    name = HUB_MONITOR_FMT % hub
    return Path(cards_path).parent / name, hub_cards_dir(root) / name


def hub_monitor_path(root, hub, *, cards_path) -> Path:
    """讀寫共用：卡檔旁優先，只有舊帳本時沿用 sessions；皆無時供寫入端建於卡檔旁。"""
    current, legacy = hub_monitor_paths(root, hub, cards_path=cards_path)
    if current != legacy and not current.is_file() and legacy.is_file():
        return legacy
    return current


def hub_monitor_lock_path(root, hub) -> Path:
    """目標帳本與卡檔搬遷共用的鎖，固定使用 sessions 舊址的鎖檔。"""
    return hub_cards_dir(root) / ((HUB_MONITOR_FMT % hub) + ".lock")


def hub_cards_files_in(d) -> list:
    """卡檔目錄 d（＝{root}/sessions）的所有使用者 hub 卡檔：人格新址 ≻ d/hub-cards-*.yaml ≻ 舊 d/session-cards-*.yaml；
    personal 先、其餘依中心名字母序。系統 hub（hub-cards.yaml）不在此列（見 system_hub_cards_path）。"""
    found = {}
    for name in PERSONA_CARDS_NAMES:
        try:
            for f in Path(d).parent.glob("personas/hub-*/ledgers/%s" % name):
                if f.is_file():
                    found.setdefault(hub_of_cards_path(f), f)
        except OSError:
            pass
    for prefix in (HUB_CARDS_PREFIX, LEGACY_CARDS_PREFIX):
        try:
            for f in Path(d).glob("%s-*.yaml" % prefix):
                m = HUB_CARDS_RE.match(f.name)
                if m and f.is_file() and m.group(1) != SYSTEM_HUB:
                    found.setdefault(m.group(1), f)
        except OSError:
            pass
    return [found[h] for h in sorted(found, key=lambda h: (h != DEFAULT_HUB, h))]


def hub_cards_files(root) -> list:
    """root 底下所有使用者 hub 卡檔，personal 先、其餘字母序。"""
    return hub_cards_files_in(hub_cards_dir(root))


def has_hub_cards(d) -> bool:
    """目錄 d 是否含任一使用者 hub 卡檔（新舊檔名皆算）。"""
    return bool(hub_cards_files_in(d))


def hub_of_cards_path(path):
    """卡檔路徑 → 中心名（hub-cards-{k}.yaml／session-cards-{k}.yaml → k；personas/hub-{k}/ledgers/hub-cards.yaml → k；
    sessions/hub-cards.yaml → 系統 hub；其他 → None）。"""
    p = Path(str(path))
    if p.name in PERSONA_CARDS_NAMES and p.parent.name == "ledgers" and p.parent.parent.name.startswith("hub-"):
        return p.parent.parent.name[4:]
    if p.name == hub_cards_name(SYSTEM_HUB):
        return SYSTEM_HUB
    m = HUB_CARDS_RE.match(p.name)
    return m.group(1) if m else None


def root_of_cards_path(path):
    """卡檔 → 所在 .ai-core 根（sessions/*.yaml → 上兩層；personas/hub-x/ledgers/*.yaml → 上四層）。"""
    p = Path(str(path))
    if p.parent.name == "ledgers" and p.parent.parent.parent.name == "personas":
        return p.parent.parent.parent.parent
    return p.parent.parent
