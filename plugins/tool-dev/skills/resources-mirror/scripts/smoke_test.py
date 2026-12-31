#!/usr/bin/env python3
"""resources-mirror 冒煙測試（全在暫存目錄，不碰桌面）：平放只留最新、跨副檔名不互刪、手改保護、off、拉回、路由（副檔名比對＋修訂標記擋）、無路由全量同步。
用法：python3 smoke_test.py   → 全過 exit 0"""
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import resources_mirror as rm  # noqa: E402

fails = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def docx(p: Path, marked=False):
    body = '<w:p><w:pPr><w:pStyle w:val="DocxRevNew"/></w:pPr></w:p>' if marked else "<w:p/>"
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')
    return p


def main():
    os.environ.pop(rm.ENV_KEY, None)
    with tempfile.TemporaryDirectory() as t:
        td = Path(t) / "task"
        res, mir = td / "resources", Path(t) / "mirror"
        res.mkdir(parents=True)
        (td / "TASK.md").write_text(f'---\n{rm.CFG_KEY}: "{mir}"  # 測試\n---\n', encoding="utf-8")

        # 1 平放只留最新（docx 走 docx_style；pdf 走通用規則；同 stem 不同副檔名不互刪）
        v1, v2 = docx(res / "報告_v1.docx"), docx(res / "報告_v2.docx")
        p1 = res / "報告_v1.pdf"
        p1.write_bytes(b"pdf1")
        rm.mirror(v1)
        rm.mirror(p1)
        rm.mirror(v2)
        names = sorted(p.name for p in mir.iterdir())
        check("docx 新版取代舊版、pdf 不受影響", names == ["報告_v1.pdf", "報告_v2.docx"])
        p2 = res / "報告_final.pdf"
        p2.write_bytes(b"pdf-final")
        rm.mirror(p2)
        check("通用規則：final 取代 v1（pdf）", sorted(p.name for p in mir.glob("*.pdf")) == ["報告_final.pdf"])

        # 2 無版號檔＝同名覆蓋，不動他檔
        img = res / "封面.png"
        img.write_bytes(b"a")
        rm.mirror(img)
        img.write_bytes(b"bb")
        rm.mirror(img)
        check("無版號檔同名覆蓋", (mir / "封面.png").read_bytes() == b"bb")

        # 3 手改保護：鏡像內舊副本與來源不同 → 不刪
        (mir / "報告_v2.docx").write_bytes(b"hand-edited")
        v3 = docx(res / "報告_v3.docx")
        rm.mirror(v3)
        check("手改舊副本保留", (mir / "報告_v2.docx").read_bytes() == b"hand-edited" and (mir / "報告_v3.docx").exists())

        # 4 拉回：鏡像副本較新且不同 → 備份來源後覆蓋
        time.sleep(0.05)
        (mir / "報告_v3.docx").write_bytes(b"newer-hand")
        bak, _m = rm.pull(v3)
        check("拉回：備份＋覆蓋", bak is not None and bak.is_file() and v3.read_bytes() == b"newer-hand")
        bak.unlink()

        # 5 off
        n0 = len(list(mir.iterdir()))
        check("--mirror off 不鏡像", rm.mirror(img, "off") is None and len(list(mir.iterdir())) == n0)

        # 6 無路由全量同步：每份文件只鏡像最新、略過 archived/
        mir2 = Path(t) / "mirror2"
        (res / "archived").mkdir(exist_ok=True)
        (res / "archived" / "報告_v9.pdf").write_bytes(b"old")
        subprocess.run([sys.executable, str(HERE / "resources_mirror.py"), "--sync", str(td), "--mirror", str(mir2)], check=True)
        got = sorted(p.name for p in mir2.iterdir())
        check("無路由 --sync 每份文件最新版", got == ["報告_final.pdf", "報告_v3.docx", "封面.png"])

        # 7 路由：副檔名須相同；含修訂標記不進；路由外殘檔只提示
        docx(res / "報告_v4（審閱版）.docx", marked=True)
        docx(res / "報告_v3（審閱版）.docx")
        (res / "報告_v3（審閱版）.pdf").write_bytes(b"pdf-review")
        (td / "routes.yaml").write_text("routes:\n"
                                        "  - {doc: 報告, accept: [審閱版], to: 對外/報告（審閱版）.docx}\n"
                                        "  - {doc: 報告, accept: [審閱版], to: 對外/報告（審閱版）.pdf}\n", encoding="utf-8")
        (td / "TASK.md").write_text(f'---\n{rm.CFG_KEY}: "{mir}"\n{rm.ROUTES_KEY}: "routes.yaml"\n---\n', encoding="utf-8")
        (mir / "對外").mkdir()
        (mir / "對外" / "舊名.pdf").write_bytes(b"x")
        r = subprocess.run([sys.executable, str(HERE / "resources_mirror.py"), "--sync", str(td)], capture_output=True, text=True)
        out = mir / "對外"
        ok_docx = (out / "報告（審閱版）.docx").is_file() and not rm.has_rev_marks(out / "報告（審閱版）.docx")
        check("路由：docx 挑乾淨最新、pdf 各歸各", ok_docx and (out / "報告（審閱版）.pdf").read_bytes() == b"pdf-review")
        check("路由：路由外殘檔只提示不刪", (out / "舊名.pdf").exists() and "路由外檔案" in r.stderr)
        check("路由：未命中只提示", rm.mirror(img) is None)
        # 8 DesktopCopyLaw：既有副本（假桌面子資料夾）就地更新、不另開；查無才在真桌面開新子目錄
        real, desk = Path(t) / "real", Path(t) / "desk"
        (desk / "團隊規範").mkdir(parents=True)
        real.mkdir()
        (desk / "團隊規範" / "手冊（簡報手冊版）.pdf").write_bytes(b"old")
        os.environ["AI_CORE_DESK_DIR"] = str(desk)
        rm._win_desktop = lambda: real
        man = res / "手冊（簡報手冊版）.pdf"
        man.write_bytes(b"new")
        got = rm.desktop_copy(man, "手冊 簡報手冊版")
        check("桌面：既有副本就地更新", (desk / "團隊規範" / man.name).read_bytes() == b"new" and len(got) == 1)
        check("桌面：有既有副本不另開資料夾", not any(real.iterdir()))
        other = res / "新文件.pdf"
        other.write_bytes(b"n")
        got = rm.desktop_copy(other, "新文件 簡報手冊版")
        check("桌面：查無既有副本才在真桌面開子目錄", got == [real / "新文件 簡報手冊版" / "新文件.pdf"] and got[0].is_file())
        (desk / "團隊規範" / "報告_v3.pdf").write_bytes(b"pdf1")
        (res / "報告_v3.pdf").write_bytes(b"pdf1")  # 舊版與來源同內容＝非手改，可移除
        shutil_copy = (res / "報告_v4.pdf")
        shutil_copy.write_bytes(b"v4")
        rm.desktop_copy(shutil_copy)
        check("桌面：版號文件更新到舊版所在處並移除舊版", (desk / "團隊規範" / "報告_v4.pdf").is_file() and not (desk / "團隊規範" / "報告_v3.pdf").exists())
        loose = Path(t) / "封面.png"
        loose.write_bytes(b"x")
        r = subprocess.run([sys.executable, str(HERE / "resources_mirror.py"), "--mirror", "{desk}/x", str(loose)], capture_output=True, text=True)
        check("{desk} 佔位解析到假桌面", (desk / "x" / "封面.png").is_file())
    print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
