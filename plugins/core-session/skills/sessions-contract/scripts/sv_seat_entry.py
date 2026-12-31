"""sv_seat_entry：`seat-enter` 的角色／scope 對照表與參數展開。

定義：六種座位組合轉成既有進場子命令的 argv。
規則：只組 argv，不寫檔；不適用的旗標由 parser 報錯。
架構：sv_cli.build_parser 呼叫 register，sv_cli.main 呼叫 parse；test=tests/test_sv_cli.py。
流程：δ = (role, scope, 旗標) → 既有子命令 argv。
"""
import argparse
from pathlib import Path
from typing import NamedTuple


class SeatEntry(NamedTuple):
    command: str
    fixed_flags: tuple
    options: tuple
    rules: tuple
    off_argv: tuple = ()
    off_scope: str = ""


_SEAT_COMMON_OPTIONS = ("--here", "--ccs", "--shell-switch", "--force", "--apply")
_SEAT_DISCUSS_OPTIONS = _SEAT_COMMON_OPTIONS + ("--live-ccs",)
_SEAT_DEVELOP_OPTIONS = _SEAT_COMMON_OPTIONS + ("--budget", "--codex-local")
_DISCUSS_RULES = ("session-discuss/SKILL.md",)
_DEVELOP_RULES = ("session-develop/SKILL.md",)
_HUB_RULES = ("sessions-contract/references/hub-acs.formula.md",)
_PROD_RULES = ("prod-mode/references/prod-mode.formula.md",)
_SKILLS_ROOT = Path(__file__).resolve().parents[2]

# 規則路徑相對 skills/。off_argv 的 ACS 由呼叫端代入，再依舊流程決定是否續行 off_scope。
SEAT_ENTRIES = {
    ("discuss", "normal"): SeatEntry("discuss-enter", (), _SEAT_DISCUSS_OPTIONS, _DISCUSS_RULES),
    ("discuss", "hub"): SeatEntry("discuss-enter", ("--hub",), _SEAT_DISCUSS_OPTIONS,
                                 _DISCUSS_RULES + ("session-hub-discuss/SKILL.md",) + _HUB_RULES,
                                 ("hub-temp", "{acs}", "off"), "normal"),
    ("discuss", "prod"): SeatEntry("discuss-enter", ("--prod",), _SEAT_DISCUSS_OPTIONS,
                                  _DISCUSS_RULES + ("session-prod-discuss/SKILL.md",) + _PROD_RULES),
    ("develop", "normal"): SeatEntry("develop-enter", (), _SEAT_DEVELOP_OPTIONS, _DEVELOP_RULES),
    ("develop", "hub"): SeatEntry("develop-enter", ("--hub",), _SEAT_DEVELOP_OPTIONS,
                                 _DEVELOP_RULES + ("session-hub-develop/SKILL.md",) + _HUB_RULES,
                                 ("hub-temp", "{acs}", "off"), "normal"),
    ("develop", "prod"): SeatEntry("develop-enter", ("--prod",), _SEAT_DEVELOP_OPTIONS,
                                  _DEVELOP_RULES + ("session-prod-develop/SKILL.md",) + _PROD_RULES),
}


def expand(args, parser):
    entry = SEAT_ENTRIES[args.role, args.scope]
    if args.role == "develop" and args.topic is not None:
        parser.error("開發端指派備註由呼叫端原樣交給 task-run --detach")

    argv = [f"{flag}={value}" for flag, value in
            (("--config", args.config), ("--cards", args.cards), ("--cards-hub", args.cards_hub))
            if value is not None]
    argv.extend((entry.command, *entry.fixed_flags))
    for flag in dict.fromkeys(flag for seat in SEAT_ENTRIES.values() for flag in seat.options):
        value = getattr(args, flag[2:].replace("-", "_"))
        if value is None or value is False:
            continue
        if flag not in entry.options:
            parser.error(f"{flag} 不適用於 {args.role}/{args.scope}")
        if flag == "--budget" and not args.apply:
            parser.error("--budget 會寫入本窗門檻設定，須帶 --apply")
        argv.append(flag if value is True else f"{flag}={value}")
    if args.acs is not None:
        argv.extend(("--", args.acs))
        if args.topic is not None:
            argv.append(args.topic)
    return argv


def parse(parser, argv):
    """一般子命令原樣回傳；seat-enter 展開成既有進場子命令再解析。"""
    args = parser.parse_args(argv)
    if args.cmd != "seat-enter":
        return args
    legacy = parser.parse_args(expand(args, parser))
    for rule in SEAT_ENTRIES[args.role, args.scope].rules:
        try:
            (_SKILLS_ROOT / rule).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            parser.error(f"座位規則無法讀取：{rule}；請檢查 core-session 安裝")
    return legacy


def register(sub):
    """掛 seat-enter 子命令。"""
    p = sub.add_parser("seat-enter", help="依角色與 scope 轉送進場（預設 dry-run）", allow_abbrev=False)
    p.add_argument("--role", choices=tuple(dict.fromkeys(role for role, _ in SEAT_ENTRIES)), required=True)
    p.add_argument("--scope", choices=tuple(dict.fromkeys(scope for _, scope in SEAT_ENTRIES)), required=True)
    p.add_argument("acs", nargs="?", help="[repo:]acs；僅 hub discuss 可省略")
    p.add_argument("topic", nargs="?", help="僅 discuss 的 topic 位置參數")
    p.add_argument("--here", action="store_true"); p.add_argument("--ccs")
    p.add_argument("--shell-switch", help=argparse.SUPPRESS)
    p.add_argument("--force", action="store_true"); p.add_argument("--apply", action="store_true")
    p.add_argument("--live-ccs", help="僅 discuss：覆寫 Live 清單")
    p.add_argument("--budget", help="僅 develop，須帶 --apply：off｜N（%%）｜clear")
    p.add_argument("--codex-local", action="store_true", help="僅 develop：要求 Codex 單卡本機進場")
