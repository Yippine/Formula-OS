#!/usr/bin/env python3
"""check-aspect.py — pptx 圖片長寬比機械閘（r7 新增，turn 085/086 教訓）
用法: python3 check-aspect.py <pptx> [out.txt] [--tol 0.02]
解析每張 p:pic：a:ext(cx,cy) 之框比 vs 來源媒體像素比（含 a:srcRect 裁切修正）。
偏差 > tol 即 FAIL（= 圖片被拉伸/壓扁，sizing:cover 在 PowerPoint COM 渲染可能退化為 stretch）。
"""
import sys, zipfile, re, io
from xml.etree import ElementTree as ET
from PIL import Image
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','rel':'http://schemas.openxmlformats.org/package/2006/relationships'}
def main():
    argv=sys.argv[1:]; tol=0.02
    if '--tol' in argv:
        i=argv.index('--tol'); tol=float(argv[i+1]); del argv[i:i+2]
    args=[a for a in argv if not a.startswith('--')]
    pptx=args[0]; out=args[1] if len(args)>1 else None
    z=zipfile.ZipFile(pptx); lines=[f'檔案: {pptx}  容忍: {tol*100:.0f}%']; fails=0; total=0
    slides=sorted([n for n in z.namelist() if re.match(r'ppt/slides/slide\d+\.xml$',n)])
    for sn in slides:
        rels=ET.fromstring(z.read(sn.replace('slides/','slides/_rels/')+'.rels'))
        rmap={r.get('Id'):r.get('Target') for r in rels.findall('rel:Relationship',NS)}
        root=ET.fromstring(z.read(sn))
        for pic in root.iter('{%s}pic'%NS['p']):
            total+=1
            name=pic.find('.//p:cNvPr',NS).get('name')
            blip=pic.find('.//a:blip',NS); rid=blip.get('{%s}embed'%NS['r'])
            media='ppt/'+rmap[rid].replace('../','')
            im=Image.open(io.BytesIO(z.read(media))); sw,sh=im.size
            src=pic.find('.//a:srcRect',NS)
            l,t,rr,b=[int(src.get(k,'0'))/100000 if src is not None else 0 for k in ('l','t','r','b')]
            eff_w=sw*(1-l-rr); eff_h=sh*(1-t-b)
            ext=pic.find('.//a:xfrm/a:ext',NS); cx,cy=int(ext.get('cx')),int(ext.get('cy'))
            box=cx/cy; srcr=eff_w/eff_h; dev=abs(box-srcr)/srcr
            flag='FAIL' if dev>tol else 'ok'
            if dev>tol: fails+=1
            lines.append(f'{sn.split("/")[-1]} {name:<14} 來源{sw}x{sh} 裁切後比{srcr:.3f} 框比{box:.3f} 偏差{dev*100:5.1f}% {flag}')
    lines.append(f'圖片總數: {total}  變形(FAIL): {fails}')
    txt='\n'.join(lines); print(txt)
    if out: open(out,'w').write(txt+'\n')
    sys.exit(1 if fails else 0)
main()
