"""unit_id — UnitIdLaw（D68.3 統一編號）：待裁／待批單位的正規編號＝「提出輪.序」。

定義：T1 在 turn t 寫 `⊢ 待裁 D{a}.{k}` → 正規編號 D{t}.{k}＝白話 `D{t:03}.{k}`＝TASKLIST src `{acs}/{t}/D{k}`。
規則：
  R1 查找鍵 (輪, 序)：字面編號與正規編號都能指到同一單位（回「D1.1 可」或「D2.1 可」皆可）
  R2 衝突（某單位的字面編號＝另一單位的正規編號）→ 正規編號為準
流程：decision_ledger.build 以 canon_map 建查找表；item_sync 的 src 與 mode 指名同規則。
test=sessions-contract/scripts/tests/test_plain_item_sync.py
"""


def canon_map(decisions, canon):
    """decisions {did: row(turn)}、canon（decision_ledger._canon）→ {(輪, 序): did}；字面鍵先放、正規鍵後寫覆蓋（R2）。"""
    out = {canon(k): k for k in decisions}
    for k, d in decisions.items():
        c = canon(k)
        if isinstance(c, tuple):
            out[(d["turn"], c[1])] = k
    return out
