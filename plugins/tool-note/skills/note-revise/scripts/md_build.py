"""note-revise 標記版本體：Base × 新版（× Accept(v_n)）→ 帶標記的 md 本文、異動清單、統計。

迭代式：新增／修改詞元＝New；累積式：對 Accept(v_n)（prev）也有變 → New，否則 → Prev（三方比對）。刪除一律 Deleted。
"""
import os
from pathlib import Path

import md_images
import md_marks as mm
from md_blocks import TEXT_KINDS, align
from md_marks import IMG_LINE, changed_idx, open_tag, render_pair, render_runs, tokens

_ZH = {"New": "新", "Prev": "前", "Deleted": "刪"}
_REMOTE = ("http://", "https://", "data:", "//")


class Ctx:
    """build 的執行環境。images_out：衍生圖→原圖（OutDir 相對路徑）；warnings：給 stderr。"""

    def __init__(self, mode, out_dir, assets_rel, no_images=False, sha_base=None, sha_prev=None):
        self.mode, self.out_dir, self.assets_rel, self.no_images = mode, Path(out_dir), assets_rel, no_images
        self.sha_base, self.sha_prev = sha_base or {}, sha_prev or {}
        self.images_out, self.warnings, self.dry = {}, [], False


# ---------- 圖片鍵（判同） ----------
def _abs(ctx, rel):
    return Path(os.path.normpath(os.path.join(ctx.out_dir, rel)))


def _is_remote(p):
    return p.startswith(_REMOTE)


def _new_key(b, ctx):
    p = b.content
    if not _is_remote(p) and _abs(ctx, p).is_file():
        return "img:" + md_images.sha256(_abs(ctx, p))
    return "img:path:" + p


def _old_key(b, ctx, shamap):
    p = b.content
    rec = shamap.get(p)
    if rec:
        return "img:" + rec
    return _new_key(b, ctx)


def _same(old, ctx, shamap, new):
    p = old.content
    if _is_remote(p) or _is_remote(new.content):
        return p == new.content
    return md_images.same_image(_abs(ctx, p), shamap.get(p), _abs(ctx, new.content))


def assign_image_keys(base, new, prev, ctx):
    """N 的圖片鍵向 Base 對齊；Base／prev 的圖片鍵向 N 對齊（同圖同鍵）。"""
    for b in new:
        if b.kind == "image":
            b.ikey = _new_key(b, ctx)
    for old, shamap in ((base, ctx.sha_base), (prev, ctx.sha_prev)):
        for a in old or []:
            if a.kind != "image":
                continue
            a.ikey = _old_key(a, ctx, shamap)
            if any(b.kind == "image" and b.ikey == a.ikey for b in new):
                continue  # 已有內容相同的新圖＝同一張圖（可能只是移位），不得再被相似圖搶走
            for b in new:
                if b.kind == "image" and a.ikey != b.ikey and _same(a, ctx, shamap, b):
                    a.ikey = b.ikey
                    break


# ---------- 行內／行級輸出 ----------
def _block_runs(content, kind_fn):
    """整行新增／刪除：fmt 併入相鄰詞元的狀態（避免 Accept 後留下孤立的 ****）。kind_fn(idx, tok)->kind。"""
    toks, runs, idx, last = tokens(content), [], 0, None
    for t in toks:
        if t.kind == "fmt":
            runs.append([t.text, last, t.attn, True])
            continue
        last = kind_fn(idx, t)
        idx += 1
        runs.append([t.text, last, t.attn, False])
    first = next((r[1] for r in runs if not r[3]), None)
    for r in runs:
        if r[3] and r[1] is None:
            r[1] = first
    return render_runs([(r[0], r[1], r[2]) for r in runs], block=True)


def _row_line(b, cells):
    return b.prefix + "| " + " | ".join(cells) + " |"


class Builder:
    def __init__(self, base, new, prev, ctx):
        self.A, self.N, self.P, self.ctx = base, new, prev, ctx
        self.out, self.changes, self.pending = [], [], []
        self.stats = {"新增": 0, "刪除": 0, "修改": 0, "圖新": 0, "圖刪": 0, "換圖": 0, "區塊新": 0, "區塊刪": 0}
        self.head, self.pre, self.post = "", {}, []
        self.pmap = {}

    # -- 工具 --
    def blank(self):
        if self.out and self.out[-1].strip():
            self.out.append("")

    def log(self, op, line, old, new, stat=None):
        self.stats[stat or op] += 1
        self.changes.append({"n": len(self.changes) + 1, "op": op, "loc": f"L{line} §{self.head or '-'}",
                             "old": old[:60], "new": new[:60]})

    def kind_of(self, n):
        return "Prev" if self.ctx.mode == "cumulative" and self.P is not None and self.pmap.get(id(n)) is not None else "New"

    def status_fn(self, n, pb=None, cell=None):
        if self.ctx.mode != "cumulative" or self.P is None:
            return lambda i, t: "New"
        pb = pb if pb is not None else self.pmap.get(id(n))
        if pb is None:
            return lambda i, t: "New"
        if cell is not None:
            ptxt, ntxt = (pb.cells[cell] if pb.cells and cell < len(pb.cells) else ""), n.cells[cell]
        else:
            ptxt, ntxt = pb.content, n.content
        cp = changed_idx(tokens(ptxt), tokens(ntxt))
        return lambda i, t: "New" if i in cp else "Prev"

    # -- 前處理 --
    def prepare(self):
        pending = []
        for b in self.N:
            if b.kind == "blank":
                pending.append(b.raw)
            elif b.kind != "tsep":
                self.pre[id(b)] = pending
                pending = []
        self.post = pending
        assign_image_keys(self.A, self.N, self.P, self.ctx)
        if self.P is not None:
            for tag, p, n in align(self.P, self.N):
                if tag in ("eq", "pair"):
                    self.pmap[id(n)] = p

    # -- 區塊輸出 --
    def emit_row(self, line, header_tsep):
        if header_tsep is not None and self.out and self.out[-1].lstrip().startswith("|"):
            self.out.append("")
        self.out.append(line)
        if header_tsep is not None:
            self.out.append(header_tsep)
            self.out.extend(self.pending)
            self.pending = []

    def label_block(self, kind, b):
        mer = b.raw.lstrip().lower().startswith(("```mermaid", "~~~mermaid"))
        what = "以下 HTML 區塊" if b.kind == "html" else ("以下 mermaid 區塊" if mer else "以下程式碼區塊")
        text = f"〔{_ZH[kind]}〕{what}"
        self.blank()
        lb = "html" if b.kind == "html" else "fence"
        self.out.append(open_tag(kind, False, label=True, label_block=lb if kind == "Deleted" else None) + text + mm.close_tag(kind))
        self.out.extend(b.raw.split("\n"))
        self.stats["區塊新" if kind != "Deleted" else "區塊刪"] += 1

    def emit_image(self, b, kind, overwritten=False):
        ctx = self.ctx
        m = IMG_LINE.match(b.raw)
        alt, path = m.group(1), m.group(2)
        deriv = None
        if ctx.no_images or _is_remote(path) or not _abs(ctx, path).is_file() or overwritten:
            if not ctx.no_images and not overwritten:
                ctx.warnings.append(f"圖片無法加框（遠端或檔案不存在）：{path}")
        else:
            name = Path(path).stem
            dst_rel = f"{ctx.assets_rel}/{name}.rev-{ {'New': 'new', 'Prev': 'prev', 'Deleted': 'del'}[kind] }.png"
            n = 2
            while dst_rel in ctx.images_out and ctx.images_out[dst_rel] != path:
                dst_rel = f"{ctx.assets_rel}/{name}-{n}.rev-{ {'New': 'new', 'Prev': 'prev', 'Deleted': 'del'}[kind] }.png"
                n += 1
            ok = Path(path).suffix.lower() != ".svg" if ctx.dry else md_images.frame(_abs(ctx, path), _abs(ctx, dst_rel), kind)
            if ok:
                deriv = dst_rel
                ctx.images_out[dst_rel] = path
            else:
                ctx.warnings.append(f"圖片無法加框（SVG 或格式不支援）：{path}")
        shown = deriv or path
        self.blank()
        self.out.append(f"![〔{_ZH[kind]}〕{alt}](<{shown}>)" if mm.needs_wrap(shown) else f"![〔{_ZH[kind]}〕{alt}]({shown})")
        cap = alt or Path(path).name
        txt = f"〔刪〕圖：舊版圖已被同名覆蓋（{cap}）" if overwritten else f"〔{_ZH[kind]}〕圖：{cap}"
        self.out.append(open_tag(kind, False, label=True) + txt + mm.close_tag(kind))
        if overwritten:
            ctx.warnings.append(f"舊版圖已被同名覆蓋，無法加框：{path}（建議換圖用新檔名）")

    def del_block(self, a, line):
        loc = f"L{line} §{self.head or '-'}"
        if a.kind in TEXT_KINDS:
            if a.kind not in ("item", "quote"):
                self.blank()
            self.out.append(a.prefix + _block_runs(a.content, lambda i, t: "Deleted"))
            if a.kind not in ("item", "quote"):
                self.out.append("")
            self.log("刪除", line, a.content, "")
        elif a.kind == "row":
            cells = [render_runs([(c, "Deleted", False)], block=True) if c else "" for c in a.cells]
            if self._defer_flag:
                self.pending.append(_row_line(a, cells))
            else:
                self.emit_row(_row_line(a, cells), a.tsep_after)
            self.log("刪除", line, " | ".join(a.cells), "")
        elif a.kind in ("fence", "html"):
            self.label_block("Deleted", a)
            self.changes.append({"n": len(self.changes) + 1, "op": "區塊刪", "loc": loc, "old": a.raw.split("\n")[0][:60], "new": ""})
        elif a.kind == "image":
            self.emit_image_del(a, line)

    def emit_image_del(self, a, line):
        ow = False
        for b in self.N:
            if b.kind == "image" and b.content == a.content and a.ikey != b.ikey:
                ow = True
        self.emit_image(a, "Deleted", overwritten=ow)
        self.changes.append({"n": len(self.changes) + 1, "op": "圖刪", "loc": f"L{line} §{self.head or '-'}", "old": a.content[:60], "new": ""})
        self.stats["圖刪"] += 1

    def new_block(self, n):
        kind = self.kind_of(n)
        if n.kind in TEXT_KINDS:
            sf = self.status_fn(n)
            self.out.append(n.prefix + _block_runs(n.content, sf))
            self.log("新增", n.line, "", n.content, "新增")
        elif n.kind == "row":
            cells = []
            for ci, c in enumerate(n.cells):
                sf = self.status_fn(n, cell=ci)
                cells.append(_block_runs(c, sf) if c else "")
            self.emit_row(_row_line(n, cells), n.tsep_after)
            self.log("新增", n.line, "", " | ".join(n.cells), "新增")
        elif n.kind in ("fence", "html"):
            self.label_block(kind, n)
            self.changes.append({"n": len(self.changes) + 1, "op": "區塊新", "loc": f"L{n.line} §{self.head or '-'}", "old": "", "new": n.raw.split("\n")[0][:60]})
        elif n.kind == "image":
            self.emit_image(n, kind)
            self.changes.append({"n": len(self.changes) + 1, "op": "圖新", "loc": f"L{n.line} §{self.head or '-'}", "old": "", "new": n.content[:60]})
            self.stats["圖新"] += 1
        else:
            self.out.extend(n.raw.split("\n"))

    def pair_block(self, a, n):
        if n.kind == "row":
            cells, changed = [], False
            for ci, c in enumerate(n.cells):
                s, ch = render_pair(a.cells[ci], c, self.status_fn(n, cell=ci))
                cells.append(s)
                changed |= ch
            self.emit_row(_row_line(n, cells), n.tsep_after)
            self.log("修改", n.line, " | ".join(a.cells), " | ".join(n.cells))
            return
        s, ch = render_pair(a.content, n.content, self.status_fn(n))
        self.out.append(n.prefix + s)
        if ch:
            self.log("修改", n.line, a.content, n.content)

    def run(self):
        self.prepare()
        ops = self._pair_swaps(self._hoist_dels(align(self.A, self.N)))
        self._ops = ops
        for i, (tag, a, n) in enumerate(ops):
            if n is not None:
                if n.kind == "heading":
                    self.head = n.content[:30]
                self.out.extend(self.pre.get(id(n), []))
            if tag == "eq":
                if n.kind == "row":
                    self.emit_row(n.raw, n.tsep_after)
                else:
                    self.out.extend(n.raw.split("\n"))
            elif tag == "pair":
                self.pair_block(a, n)
            elif tag == "new":
                self.new_block(n)
            else:
                nxt = next((o[2] for o in ops[i + 1:] if o[2] is not None), None)
                self._defer_flag = bool(a.kind == "row" and a.tsep_after is None and nxt is not None
                                        and nxt.kind == "row" and nxt.tsep_after is not None)
                nl = next((o[2].line for o in ops[i + 1:] if o[2] is not None), self.N[-1].line if self.N else 1)
                self.del_block(a, nl)
        self.out.extend(self.post)
        self._merge_swap()
        return "\n".join(self.out).rstrip("\n") + "\n", self.changes, self.stats

    def _continues_table(self, op):
        """op 輸出是否接在上一個表格列之後（同一張表的連續列，其間無空行、非新表頭）。"""
        blk = op[2] if op[2] is not None else op[1]
        if blk.kind != "row" or blk.tsep_after is not None:
            return False
        return op[2] is None or not self.pre.get(id(op[2]))

    def _hoist_dels(self, ops):
        """非表格列的刪除區塊不可落在表格連續列之間（會切斷表格）→ 移到該表整段之後。"""
        res, held = [], []
        for op in ops:
            last = next((o for o in reversed(res) if o[0] != "x"), None)
            in_tbl = last is not None and (last[2] or last[1]).kind == "row"
            if op[0] == "del" and op[1].kind != "row" and (in_tbl or held):
                held.append(op)
                continue
            if held and not self._continues_table(op):
                res.extend(held)
                held = []
            res.append(op)
        return res + held

    def _pair_swaps(self, ops):
        """連續的 del／new 區間內，被刪圖片與新增圖片依圖說（alt）相同、否則唯一對唯一，配成相鄰一對（〔刪〕在前）。"""
        res, i = [], 0
        while i < len(ops):
            j = i
            while j < len(ops) and ops[j][0] in ("del", "new"):
                j += 1
            seg = ops[i:j] if j > i else [ops[i]]
            i = max(j, i + 1)
            dimg = [o for o in seg if o[0] == "del" and o[1].kind == "image"]
            nimg = [o for o in seg if o[0] == "new" and o[2].kind == "image"]
            if dimg and nimg and len(seg) > 1:
                seg = self._reorder_pairs(seg, dimg, nimg)
            res.extend(seg)
        return res

    @staticmethod
    def _alt(blk):
        m = IMG_LINE.match(blk.raw)
        return m.group(1).strip() if m else ""

    def _reorder_pairs(self, seg, dimg, nimg):
        pairs, used = {}, set()
        for d in dimg:
            cand = [n for n in nimg if id(n) not in used and self._alt(n[2]) == self._alt(d[1]) and self._alt(d[1])]
            if not cand and len(dimg) == 1 and len(nimg) == 1:
                cand = nimg
            if cand:
                pairs[id(cand[0])] = d
                used.add(id(cand[0]))
        moved = {id(d) for d in pairs.values()}
        out = []
        for o in seg:
            if id(o) in moved:
                continue
            if id(o) in pairs:
                out.append(pairs[id(o)])
            out.append(o)
        return out

    def _merge_swap(self):
        """相鄰的「圖刪＋圖新」合併為「換圖」。"""
        res = []
        for c in self.changes:
            if res and res[-1]["op"] == "圖刪" and c["op"] == "圖新":
                res[-1] = {"n": 0, "op": "換圖", "loc": c["loc"], "old": res[-1]["old"], "new": c["new"]}
                self.stats["換圖"] += 1
                self.stats["圖刪"] -= 1
                self.stats["圖新"] -= 1
            else:
                res.append(c)
        for i, c in enumerate(res, 1):
            c["n"] = i
        self.changes[:] = res


def build(base_blocks, new_blocks, prev_blocks, ctx):
    """回傳 (view_body, changes, stats)。prev_blocks＝Accept(v_n)（累積式才給）。"""
    b = Builder(base_blocks, new_blocks, prev_blocks, ctx)
    b._defer_flag = False
    return b.run()
