"""Measure ink in manually identified handwritten fragments. Never write images."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

def page(path, n):
    if path.suffix.lower()=='.pdf':
        import pypdfium2 as pdf
        with pdf.PdfDocument(path) as doc:
            p=doc[n-1]
            bitmap=p.render(scale=2200/max(p.get_size()))
            return np.array(bitmap.to_pil().convert('L'))
    with Image.open(path) as im:
        im.seek(n-1)
        return np.array(ImageOps.exif_transpose(im).convert('L'))

def measure(a, box):
    l,t,r,b,n=map(int,box.split(','))
    if not (0<=l<r<=1000 and 0<=t<b<=1000 and n>=2):
        raise ValueError('框用左、上、右、下、字数，坐标为千分比，至少两个字')
    h,w=a.shape
    patch=a[h*t//1000:h*b//1000, w*l//1000:w*r//1000]
    dark,light=np.percentile(patch,[3,85])
    if light-dark<30:
        raise ValueError('对比不足，缩紧选框或略过')
    y,x=np.nonzero(patch<dark*.55+light*.45)
    if len(x)<50 or x.min()==x.max():
        raise ValueError('有效墨迹不足')
    # Remove baseline tilt before taking a robust ink height.
    slope=np.polyfit(x,y,1)[0]
    if abs(slope)>.25:
        raise ValueError('行倾斜或选框异常')
    height=np.ptp(np.percentile(y-slope*x,[2,98]))+1
    width=np.ptp(np.percentile(x,[.5,99.5]))+1
    return width/n/height

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path)
    ap.add_argument('boxes',nargs='+')
    ap.add_argument('--page',type=int,default=1)
    args=ap.parse_args()
    if args.page < 1:
        ap.error('页码从 1 开始')
    a=page(args.source,args.page)
    vals=[]
    for box in args.boxes:
        try:
            ratio=measure(a,box)
        except ValueError as err:
            print(box,err)
            continue
        vals.append(ratio)
        print(box,'每字横向占位 / 墨迹高度',round(ratio,2))
    if len(vals)>=2:
        print('中位数',round(float(np.median(vals)),2),'（含字距，仅供目测校准）')
    elif not vals:
        ap.error('无可测量片段')
