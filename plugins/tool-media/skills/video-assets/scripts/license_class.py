#!/usr/bin/env python3
"""license_id -> class B/O/N/X（LicenseBaseline，arch §7.0；N 類 D140.1→U2 改判，i39 261026）。

B = 免費∧開源∧可商用∧可二次開發（預設可用）
O = 免費但非開源／條件式／需帳號額度（須 --allow 才放行）
N = 非商用授權（*-NC-*、MMAudio 等非商用模型）：預設關閉，FUG 與任何建議都不列（NcOptInLaw）；
    只有使用者主動點名要用時，AI 才提示「禁止商用、責任由使用者承擔」→ --allow <key> 放行，揭露表恆標
X = 禁用（UNKNOWN、ND、未命中規則）；--allow 不放行（授權不明無從明示責任）

CLI: license_class.py <license_id> [--allow pexels,cc-by-sa] [--json]
"""
import argparse, json, re, sys

# (regex on normalized lower id, class, allow_key)；由上而下首中即止，故 X 與 SA 排前。
_RULES = [
    (r"^(unknown|unlicensed|none|n/?a|)$|^unknown", "X", None),
    (r"^cc-by-nc-nd|^cc-by-nd", "X", None),
    (r"^(mmaudio|f5-tts|fish-speech|musicgen|rmbg-2\.0|flux\.1-dev)$", "N", "@self"),
    (r"(^|[-_ ])nc([-_ ]|$)|noncommercial|non-commercial", "N", "nc"),
    (r"^cc-by-sa", "O", "cc-by-sa"),
    (r"^(cc0|cc0-1\.0|pdm|pd|public-?domain|cc-pdm.*)$", "B", None),
    (r"^cc-by(-|$)", "B", None),
    (r"^(ofl|ofl-1\.1.*|sil-ofl.*)$", "B", None),
    (r"^(apache-2\.0.*|mit.*|isc|bsd-.*|0bsd|lgpl.*|gpl.*)$", "B", None),
    # 261106 r2：本人自我授權（self-authorized，consent 欄記原話）、自製程式音（self-made／synth）同 B 類
    (r"^(user-owned|make|self|self-made|self-authorized|synth|original)$", "B", None),
    (r"^pexels", "O", "pexels"),
    (r"^pixabay", "O", "pixabay"),
    (r"^unsplash", "O", "unsplash"),
    (r"^mixkit", "O", "mixkit"),
    (r"^lottie", "O", "lottie"),
    (r"^heygen", "O", "heygen"),
    (r"^sonniss", "O", "sonniss"),
    (r"^stability-community", "O", "stability"),
    (r"^bilibili-mul", "O", "bilibili"),
    (r"^gsap", "O", "gsap"),
    (r"^edge-tts|^edge$", "O", "edge"),
    (r"^youtube-audio", "O", "youtube-audio"),
]


def norm(license_id):
    return (license_id or "").strip().lower()


def classify(license_id):
    """回 (class, allow_key)。未命中任何規則 → X（保守）。"""
    n = norm(license_id)
    for pat, cls, key in _RULES:
        if re.search(pat, n):
            return cls, (n if key == "@self" else key)
    return "X", None


def parse_allow(s):
    if not s:
        return set()
    if isinstance(s, (list, set, tuple)):
        return {str(x).strip().lower() for x in s if str(x).strip()}
    return {x.strip().lower() for x in s.split(",") if x.strip()}


def effective(license_id, allow=()):
    """回 dict: class（原始分類）, allowed（可進渲染？）, allow_key, reason。"""
    cls, key = classify(license_id)
    allow = parse_allow(allow)
    if cls == "B":
        ok, why = True, "baseline"
    elif cls == "O":
        ok = (key in allow) or (norm(license_id) in allow)
        why = f"allowed via --allow {key}" if ok else f"class O，需 --allow {key}"
    elif cls == "N":
        ok = (key in allow) or ("nc" in allow)
        why = ("非商用授權：使用者主動要求使用，已告知「禁止商用、責任由使用者承擔」（--allow %s）" % (key if key in allow else "nc")
               if ok else "class N 非商用授權，預設關閉；僅使用者主動要求時 --allow %s" % key)
    else:
        ok, why = False, "class X 禁用（UNKNOWN／ND／未知），--allow 不放行"
    return {"license_id": license_id, "class": cls, "allow_key": key, "allowed": ok, "reason": why}



def row_verdict(rid, lid, allow=()):
    """QG2 逐列授權判定 → [(rule, status, msg)]：X 恆擋；N（非商用，預設關閉）使用者主動要求＋--allow→warn，否則 fail；O 需 --allow。"""
    e = effective(lid, allow)
    if e["class"] == "X":
        return [("LG2", "fail", f"{rid} 授權 {lid} 為 class X（UNKNOWN／ND／禁用）")]
    if e["class"] == "N":
        return [("LG2N", "warn", f"{rid} 授權 {lid} 禁止商用，責任由使用者承擔（使用者主動要求）")] if e["allowed"] else \
               [("LG2N", "fail", f"{rid} 授權 {lid} 為非商用（class N，預設關閉）：改用 B 類替代；使用者主動要求才 --allow {e['allow_key']}")]
    if e["class"] == "O" and not e["allowed"]:
        return [("LG0", "fail", f"{rid} 授權 {lid} 為 class O 且未列於 --allow（需 {e['allow_key']}）")]
    return []


def gen_model_verdict(rid, model, allow=()):
    """QG2 LG6（模型已不在商用白名單時呼叫）→ (rule, status, msg)：N／O 類經 --allow → warn，其餘 fail。"""
    ge = effective(norm(model).split("@")[0].split(":")[0], allow)
    if ge["class"] == "N" and ge["allowed"]:
        return ("LG6", "warn", f"{rid} 生成模型 {model!r} 禁止商用，責任由使用者承擔（使用者主動要求）")
    if ge["class"] == "O" and ge["allowed"]:  # 261106：edge-tts 等已 --allow 的線上服務 → 揭露表標示即可
        return ("LG6", "warn", f"{rid} 生成服務 {model!r} 屬 class O，已經 --allow {ge['allow_key']} 放行（揭露表須標示）")
    if ge["class"] == "O":
        return ("LG6", "fail", f"{rid} 生成服務 {model!r} 屬 class O，需 --allow {ge['allow_key']}")
    hint = "（非商用模型，預設關閉：使用者主動要求才 --allow %s）" % ge["allow_key"] if ge["class"] == "N" else ""
    return ("LG6", "fail", f"{rid} 生成模型 {model!r} 不在商用白名單{hint}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("license_id")
    ap.add_argument("--allow", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = effective(a.license_id, a.allow)
    print(json.dumps(r, ensure_ascii=False) if a.json else f"{r['license_id']}\t{r['class']}\t{r['reason']}")
    sys.exit(0 if r["allowed"] else 1)
