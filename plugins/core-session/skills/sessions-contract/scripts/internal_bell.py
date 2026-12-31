"""內部送件只有明確的知會才免鈴。卷軸已閱代表同意待裁案，一律照舊響。"""
import re

from routine_bell import PROGRESS

DONE = re.compile(r"(?<![\d.])100\s*%|(?<!\d)(\d+)\s*/\s*\1(?!\d)")  # 全部完成＝對方可接下一步


def information_only(body):
    """只接受完整的知會／進度格式，附加指示或不明文字一律保留鈴。"""
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if not lines:
        return False
    for line in lines:
        text = re.sub(r"^(?:純知會|僅供知悉|純通知)[：:]\s*", "", line)
        if DONE.search(text) or not (PROGRESS.fullmatch(text) or re.fullmatch(
                r"(?:純知會|純通知|僅供知悉|已收悉|進度正常|(?:⊢\s*你[：:]\s*)?(?:不用動作|無需動作|無需回覆))[。.]?", text)):
            return False
    return True
