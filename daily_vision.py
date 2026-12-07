"""Visible-screen facts only. Whole-page OCR is run once per frame."""
import re,unicodedata
from dataclasses import dataclass
from pathlib import Path
from abyss_core import Token
R=(0,0,1,1)
HEADER=(0,0,.28,.11)
RIGHT=(.72,.08,1,.98)
MIDDLE=(.19,.13,.81,.86)
FOOT=(.32,.78,1,.99)

def norm(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).casefold()

class Screen:
    def __init__(self,image,tokens):
        self.image=image.convert('RGB');self.w,self.h=image.size;self.tokens=tokens
    @classmethod
    def read(cls,image,ocr):
        import numpy as np
        from PIL import Image
        arr=np.asarray(image.convert('RGB').resize((1600,900),Image.Resampling.BICUBIC))
        rows,_=ocr(arr[:,:,::-1].copy());sx=image.width/1600;sy=image.height/900
        ts=[]
        for box,t,s in rows or []:
            xs=[x*sx for x,y in box];ys=[y*sy for x,y in box]
            ts.append(Token(t,min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys),score=float(s)))
        instance=cls(image,ts)
        # Reuse the original OCR and screenshot for native battle controls; no extra full-frame read.
        instance.native=(arr[:,:,::-1].copy(),rows,ocr)
        return instance
    def matches(self,pat,region=R,score=.90):
        x1,y1,x2,y2=region
        return [t for t in self.tokens if (t.score or 0)>=score and x1<=t.center[0]/self.w<=x2 and y1<=t.center[1]/self.h<=y2 and re.fullmatch(pat,norm(t.text),re.I)]
    def local_matches(self,pat,region=R,score=.94):
        """One independent read of the bounded target, on the same captured frame."""
        if not hasattr(self,'native'):return []
        import numpy as np
        x,y,u,v=region
        ix,iy=round(x*self.w),round(y*self.h)
        chip=self.crop(region)
        if min(chip.size)<4:return []
        scale=max(1.0,min(2.5,960/chip.width,780/chip.height))
        enlarged=chip.resize((round(chip.width*scale),round(chip.height*scale)))
        rows,_=self.native[2](np.array(enlarged)[:,:,::-1].copy())
        result=[]
        for box,t,conf in rows or []:
            if conf>=score and re.fullmatch(pat,norm(t),re.I):
                xs=[ix+px*chip.width/enlarged.width for px,py in box]
                ys=[iy+py*chip.height/enlarged.height for px,py in box]
                result.append(Token(t,min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys),score=float(conf)))
        return result
    def regional_one(self,pat,region,score=.94):
        primary=self.matches(pat,region,score)
        if primary:return primary[0] if len(primary)==1 else None
        local=self.local_matches(pat,region,score)
        return local[0] if len(local)==1 else None
    def fixed_label(self,pat,region,score=.96):
        """Read one pre-located label without splitting its glyphs into boxes."""
        if not hasattr(self,'native'):return None
        import numpy as np
        from PIL import Image
        chip=self.crop(region)
        if min(chip.size)<4:return None
        chip=chip.resize((chip.width*3,chip.height*3),Image.Resampling.BICUBIC)
        rows,_=self.native[2](np.asarray(chip)[:,:,::-1].copy(),use_det=False,use_cls=False)
        if not rows or len(rows)!=1:return None
        label,confidence=rows[0]
        if confidence<score or not re.fullmatch(pat,norm(label),re.I):return None
        x,y,u,v=region
        return Token(label,x*self.w,y*self.h,(u-x)*self.w,(v-y)*self.h,source='fixed_field_ocr',score=float(confidence))
    def one(self,pat,region=R,score=.90):
        ts=self.matches(pat,region,score)
        return ts[0] if len(ts)==1 else None
    def has(self,pat,region=R):return bool(self.matches(pat,region))
    def point(self,x,y,label):
        return Token(label,(x-.005)*self.w,(y-.005)*self.h,.01*self.w,.01*self.h,source='validated_layout',score=1)
    def crop(self,rect):
        a,b,c,d=rect
        return self.image.crop((round(a*self.w),round(b*self.h),round(c*self.w),round(d*self.h)))
    def accent(self,t,*,warm=False):
        """Affordable/enabled buttons are coloured, unlike the grey '领取' buttons."""
        import numpy as np
        x,y=t.center;x/=self.w;y/=self.h
        a=np.asarray(self.crop((max(0,x-.049),max(0,y-.025),min(1,x+.049),min(1,y+.025)))).astype('int16')
        rr,g,b=a.transpose(2,0,1)
        mask=((rr>150)&(g>55)&(rr>b+60)) if warm else (((g>50)&(g>rr*1.4)&(g>b*1.15))|((b>85)&(b>rr*1.5)&(b>g*1.16)))
        return mask.mean()>.28
    def red_dot(self,rect):
        import numpy as np,cv2
        a=np.asarray(self.crop(rect)).astype('int16');r,g,b=a.transpose(2,0,1)
        mask=((r>150)&(r>g*1.55)&(g>b*1.4)&(b<90)).astype('uint8')
        n,labels,stats,c=cv2.connectedComponentsWithStats(mask)
        return any(.004<=w/self.w<=.017 and .006<=h/self.h<=.029 and .65<=w/max(1,h)<=1.5 and area/(w*h)>.60 for x,y,w,h,area in stats[1:])
    def template(self,name,region,threshold=.84):
        from PIL import Image
        import cv2,numpy as np
        path=Path(__file__).resolve().parent/'assets'/'daily'/(name+'.png')
        if not path.is_file():return None
        with Image.open(path) as im:needle=np.array(im.convert('RGB'))
        source=np.array(self.image.resize((960,540),Image.Resampling.BILINEAR))
        x,y,u,v=region;ix,iy=round(x*960),round(y*540);roi=source[iy:round(v*540),ix:round(u*960)]
        if roi.shape[0]<needle.shape[0] or roi.shape[1]<needle.shape[1]:return None
        _,conf,_,pt=cv2.minMaxLoc(cv2.matchTemplate(roi,needle,cv2.TM_CCOEFF_NORMED))
        if conf<threshold:return None
        return self.point((ix+pt[0]+needle.shape[1]/2)/960,(iy+pt[1]+needle.shape[0]/2)/540,name)
    @property
    def lobby(self):
        return self.has('episode',(.78,.19,1,.32)) and sum(self.has(x,(.82,.36,1,.79)) for x in ('战斗','竞技场','召唤','商店'))>=3
    def live_time(self):
        t=self.one(r'剩[余餘].*(?:天|小时|小時|分).*',(.70,0,1,.23),.87)
        if not t:return None
        nums=[int(n) for n in re.findall(r'\d+',norm(t.text))]
        return t.text if nums and any(nums) else None

@dataclass(frozen=True)
class Decision:
    kind:str
    reason:str
    target:Token|None=None
    key:str=''
def tap(t,reason=None,key=''):return Decision('tap',reason or t.text,t,key)
def wait(reason):return Decision('wait',reason)
def block(reason):return Decision('block',reason)
def done(reason):return Decision('done',reason)
def skip(reason):return Decision('skip',reason)
def back(reason):return Decision('back',reason)
