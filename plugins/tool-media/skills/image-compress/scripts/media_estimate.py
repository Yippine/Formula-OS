#!/usr/bin/env python3
"""抽樣壓縮估算（純讀原檔；輸出只寫 --work）：圖片 jpg/png、影片 mp4/mov 等。"""
import argparse, json, os, random, shutil, subprocess, sys, tempfile, time
from pathlib import Path
IMG={'.jpg','.jpeg','.png'}; VID={'.mp4','.mov','.mkv','.avi','.m4v','.wmv','.flv','.webm'}
def files(root, exts):
    out=[]
    for r,_,fs in os.walk(root):
        for f in fs:
            e=os.path.splitext(f)[1].lower()
            if e in exts:
                p=os.path.join(r,f)
                try: out.append((p,os.path.getsize(p)))
                except OSError: pass
    return out
def ssim(a,b,extra=''):
    r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',a,'-i',b,'-lavfi',f'{extra}ssim','-f','null','-'],capture_output=True,text=True,errors='replace')
    for l in r.stderr.splitlines()[::-1]:
        if 'All:' in l:
            return float(l.split('All:')[1].split()[0])
    return None
def img(p,work):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None  # 相機／拼接大圖是本機自有檔，非外來炸彈
    out=[]
    im=Image.open(p); e=os.path.splitext(p)[1].lower(); px=im.size
    if e in ('.jpg','.jpeg'):
        for q in (85,90):
            o=os.path.join(work,f'{abs(hash(p))}_q{q}.jpg')
            kw=dict(quality=q,optimize=True,progressive=True)
            if 'exif' in im.info: kw['exif']=im.info['exif']
            if im.info.get('icc_profile'): kw['icc_profile']=im.info['icc_profile']
            im.convert('RGB').save(o,'JPEG',**kw); out.append((f'jpeg_q{q}',o))
    else:
        o=os.path.join(work,f'{abs(hash(p))}_opt.png'); im.save(o,'PNG',optimize=True); out.append(('png_lossless_opt',o))
        o2=os.path.join(work,f'{abs(hash(p))}_q256.png')
        try:
            im.convert('RGBA').quantize(256,method=Image.Quantize.FASTOCTREE).save(o2,'PNG',optimize=True); out.append(('png_256color',o2))
        except Exception: pass
    return px,out
def vid(p,work,secs):
    pr=json.loads(subprocess.run(['ffprobe','-v','error','-print_format','json','-show_format','-show_streams',p],capture_output=True,text=True).stdout or '{}')
    vs=[s for s in pr.get('streams',[]) if s.get('codec_type')=='video']
    dur=float(pr.get('format',{}).get('duration',0) or 0)
    info={'codec':vs[0].get('codec_name') if vs else None,'w':vs[0].get('width') if vs else None,'h':vs[0].get('height') if vs else None,'dur':dur,'bitrate':int(pr.get('format',{}).get('bit_rate',0) or 0)}
    ss=max(0,dur/2-secs/2)
    src=os.path.join(work,f'{abs(hash(p))}_src.mkv')
    subprocess.run(['ffmpeg','-y','-v','error','-ss',str(ss),'-t',str(secs),'-i',p,'-map','0:v:0','-c','copy',src])
    res=[]
    cands={'svtav1_crf32_p6':['-c:v','libsvtav1','-preset','6','-crf','32','-pix_fmt','yuv420p10le'],
           'x265_crf24_medium':['-c:v','libx265','-preset','medium','-crf','24','-x265-params','log-level=error'],
           'av1nvenc_cq32':['-c:v','av1_nvenc','-preset','p6','-cq','32','-b:v','0']}
    srcsz=os.path.getsize(src) if os.path.exists(src) else 0
    for k,a in cands.items():
        o=os.path.join(work,f'{abs(hash(p))}_{k}.mkv'); t=time.time()
        r=subprocess.run(['ffmpeg','-y','-v','error','-i',src,'-an']+a+[o],capture_output=True,text=True)
        if r.returncode or not os.path.exists(o): res.append({'m':k,'err':r.stderr[-200:]}); continue
        res.append({'m':k,'ratio':os.path.getsize(o)/srcsz if srcsz else None,'ssim':ssim(o,src),'enc_s':round(time.time()-t,1)})
    return info,res
ap=argparse.ArgumentParser(); ap.add_argument('root'); ap.add_argument('--work',required=True); ap.add_argument('--n',type=int,default=12); ap.add_argument('--vn',type=int,default=4); ap.add_argument('--secs',type=int,default=20); ap.add_argument('--out',required=True); ap.add_argument('--pool',choices=['largest','all'],default='largest')
a=ap.parse_args(); os.makedirs(a.work,exist_ok=True); random.seed(7)
tmp=tempfile.mkdtemp(prefix='estimate_',dir=a.work)  # 暫存只放自建子目錄，--work 內原有檔案不碰
rep={'root':a.root,'img':[],'vid':[]}
fi=files(a.root,IMG); fv=files(a.root,VID)
rep['img_total']=[len(fi),sum(s for _,s in fi)]; rep['vid_total']=[len(fv),sum(s for _,s in fv)]
fi.sort(key=lambda x:-x[1]); pool=fi if a.pool=='all' else fi[:200]
for p,s in random.sample(pool,min(a.n,len(pool))):
    try:
        px,outs=img(p,tmp)
        rep['img'].append({'p':p,'size':s,'px':px,'c':[{'m':m,'ratio':os.path.getsize(o)/s,'ssim':ssim(o,p,'[0:v]format=rgb24[a];[1:v]format=rgb24[b];[a][b]')} for m,o in outs]})
        for _,o in outs: os.remove(o)
    except Exception as ex: rep['img'].append({'p':p,'err':str(ex)[:200]})
fv.sort(key=lambda x:-x[1]); pool=fv[:60]
for p,s in random.sample(pool,min(a.vn,len(pool))):
    try:
        info,res=vid(p,tmp,a.secs); rep['vid'].append({'p':p,'size':s,**info,'c':res})
    except Exception as ex: rep['vid'].append({'p':p,'err':str(ex)[:200]})
    for f in Path(tmp).glob('*'): f.unlink()
shutil.rmtree(tmp,ignore_errors=True)
json.dump(rep,open(a.out,'w'),ensure_ascii=False,indent=1)
print('done',a.out)
