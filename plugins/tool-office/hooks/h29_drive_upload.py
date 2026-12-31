#!/usr/bin/env python3
"""h29 DriveUpload（UserPromptSubmit；SSOT＝skills/drive-upload/scripts/drive_upload.py、drive-upload.formula.md）

定義：比對 drive-folders.json 的 watch 與交付檔，personal 自動上傳、work 於驗收語句提醒。
規則：
  R1 比對 watch（repo 相對 glob）與交付檔，依 scope 分級
  R2 personal → 每輪背景 sync，新內容自動上傳一次
  R3 work → 語句表示驗收通過／定稿／最終版時，對未上傳且未提醒者提醒一次
  R4 fos_gate ManagedGate；無登記表或無 watch → 靜默
  R5 fail-silent
架構：UserPromptSubmit；讀寫 config/drive-folders.json、drive-folders.ledger.json；import fos_gate；委派 drive_upload.py hook；test=無（邏輯在 drive_upload.py）
流程：δ = fos_gate → 讀 watch → drive_upload.py hook → personal 上傳｜work 提醒 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import sys
from pathlib import Path

# KC：.claude/hooks → .claude/skills；外掛：{plugin}/hooks → {plugin}/skills（同包 tool-office）
SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "drive-upload" / "scripts"


def main():
    sys.path.insert(0, str(SCRIPTS))
    import drive_upload
    drive_upload.main(["hook"])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
