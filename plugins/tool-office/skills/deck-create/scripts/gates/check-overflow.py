#!/usr/bin/env python3
"""check-overflow.py — pptx 文字框溢出機械閘（r8 新增，turn 088「文字不應超出邊界」）
用法: python3 check-overflow.py <pptx> [out.txt]
對每個文字框估算：每段所需行數 = ceil(段寬 / 可用寬)，段寬以字元估（CJK=1em、ASCII=0.55em、空白=0.3em）；
所需高 = Σ行數×字級×行距 + 段後距 + 上下 inset；與框高比較。wrap=false 之段落寬 > 可用寬亦 FAIL。
容忍：所需高 ≤ 框高 + 0.08in（PowerPoint 單行不裁切，微量溢出不可見；校準自 r8 P4/P7 實測）；純 emoji 框略過。估算為保守近似，FAIL 者 MUST 目視確認；ok 不代表美觀（孤字換行另檢）。
"""
import sys, math, unicodedata
from pptx import Presentation
from pptx.util import Emu
EMU_IN=914400
def cw(ch,fs):  # 字寬（in）
    if ch==' ': return fs/72*0.3
    if unicodedata.east_asian_width(ch) in ('W','F'): return fs/72*1.0
    return fs/72*0.55
def line_h(ls,fs):  # 行高（in）：None＝未設（1.2 倍）；float＝倍數；Length＝固定行距（pt）
    return ls.pt/72 if hasattr(ls,'pt') else fs/72*(ls or 1.2)
def main():
    pptx=sys.argv[1]; out=sys.argv[2] if len(sys.argv)>2 else None
    prs=Presentation(pptx); lines=[f'檔案: {pptx}']; fails=0; total=0; orphans=0
    for si,slide in enumerate(prs.slides,1):
        for sh in slide.shapes:
            if not sh.has_text_frame or not sh.text_frame.text.strip(): continue
            if not any(c.isalnum() or unicodedata.east_asian_width(c) in ('W','F') and not (0x1F000<=ord(c)<=0x1FAFF) for c in sh.text_frame.text): continue  # 純 emoji/符號框略過
            tf=sh.text_frame; total+=1
            w=sh.width/EMU_IN; h=sh.height/EMU_IN
            li=(tf.margin_left if tf.margin_left is not None else 91440)/EMU_IN; ri=(tf.margin_right if tf.margin_right is not None else 91440)/EMU_IN
            ti=(tf.margin_top if tf.margin_top is not None else 45720)/EMU_IN; bi=(tf.margin_bottom if tf.margin_bottom is not None else 45720)/EMU_IN
            aw=w-li-ri; need=0.0; wide=False; orphan=False; fs_max=0
            wrap = tf.word_wrap is not False
            for p in tf.paragraphs:
                runs=[(r.text, (r.font.size.pt if r.font.size else 12)) for r in p.runs] or [(p.text,12)]
                fs=max(f for _,f in runs); fs_max=max(fs_max,fs)
                pw=sum(cw(c,f) for t,f in runs for c in t)
                if not wrap:
                    n=1
                    if pw>aw+0.08: wide=True
                else:
                    n=max(1,math.ceil(pw/aw)) if aw>0 else 1
                    # 孤字：最後一行僅 1–2 個 CJK 字
                    if n>1:
                        rem=pw-(n-1)*aw
                        if rem<fs/72*2.3: orphan=True
                sa=(p.space_after.pt if p.space_after else 0)/72
                need+=n*line_h(p.line_spacing,fs)+sa
            need+=ti+bi
            txt=tf.text.replace('\n','⏎')[:22]
            flag='FAIL' if (need>h+0.08 or wide) else 'ok'
            if flag=='FAIL': fails+=1
            if orphan: orphans+=1
            lines.append(f's{si} {sh.name:<12} 框{w:.2f}x{h:.2f} 需高{need:.2f} {"寬溢" if wide else ""}{"孤字" if orphan else ""} {flag}  「{txt}」')
    lines.append(f'文字框: {total}  溢出(FAIL): {fails}  孤字換行(警): {orphans}')
    t='\n'.join(lines); print(t)
    if out: open(out,'w').write(t+'\n')
    sys.exit(1 if fails else 0)
main()
