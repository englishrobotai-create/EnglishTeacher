from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from datetime import date,timedelta
from functools import lru_cache
import math,sys
ROOT=Path(__file__).resolve().parent
F=Path('/usr/share/fonts/truetype/dejavu')
if sys.platform=='win32':
    import matplotlib
    F=Path(matplotlib.get_data_path())/'fonts/ttf'
@lru_cache(None)
def font(f,n):
    return ImageFont.truetype(str(F/('DejaVu'+f+'.ttf')),n)
def render(row,day,answer=False,mode='reply'):
    topic,tr,a,b,letter,explain=row
    assert a!=b and letter in ('A','B')
    paper='#FFF9ED'; lilac='#DDD1FF'; yellow='#FFD17C'; mint='#93F3CE'; ink='#21153D'
    im=Image.new('RGB',(1080,1920),ink);d=ImageDraw.Draw(im)
    for y in range(1920):
        t=math.sin(y/1920*math.pi)
        d.line((0,y,1080,y),fill=(30+int(t*19),18+int(t*10),57+int(36*t)))
    for x,y in [(1120,105),(-80,1865)]:
        for r in range(110,510,31):d.ellipse((x-r,y-r,x+r,y+r),outline='#46316F',width=3)
    def box(x,y,w,h,r,col,edge=None):
        d.rounded_rectangle((x,y,x+w,y+h),r,col,edge,3)
    def txt(x,y,text,size,col=paper,maxw=880,face='Sans-Bold',align='lm'):
        while font(face,size).getlength(text)>maxw:size-=1
        assert size>=31, text
        coords=d.textbbox((x,y),text,font=font(face,size),anchor=align)
        assert coords[0]>=55 and coords[2]<=1025 and coords[1]>205 and coords[3]<1620,(text,coords)
        d.text((x,y),text,font=font(face,size),fill=col,anchor=align)
    def star(cx,cy,r,fill):
        d.polygon([(cx+math.cos(i*math.pi/4)*r*(.30 if i%2 else 1),cy+math.sin(i*math.pi/4)*r*(.30 if i%2 else 1)) for i in range(8)],fill)
    def wrap(text,n,maxw,face,limit):
        while n>=33:
            parts=[]
            for w in text.split():
                if parts and font(face,n).getlength(parts[-1]+' '+w)<=maxw:parts[-1]+=' '+w
                else:parts.append(w)
            if len(parts)<=limit:return parts,n
            n-=1
        raise ValueError(text)
    def block(x,y,text,n,col,maxw,face,limit):
        lines,n=wrap(text,n,maxw,face,limit)
        for i,line in enumerate(lines):txt(x,y+int((i-(len(lines)-1)/2)*n*1.28),line,n,col,maxw,face)
    if mode=='ab':
        # Keep the TikTok pinned badge area clear on a centered 3:4 crop.
        star(433,328,36,yellow);star(461,298,12,mint)
        txt(483,327,'Daily English',44,paper,308,'Serif-Bold')
        txt(977,329,day.strftime('%d / %m'),34,lilac,165,'Sans-Bold','rm')
        d.line((90,392,990,392),'#665488',3)
    else:
        star(114,282,43,yellow);star(146,248,16,mint)
        txt(179,280,'Daily English',46,paper,555,'Serif-Bold')
        txt(986,282,day.strftime('%d  /  %m'),35,lilac,230,'Sans-Bold','rm')
        d.line((90,351,990,351),'#665488',3)
    if mode=='ab':
        # One readable shot, including the central square in a profile grid.
        assert not answer
        def balanced(x,y,text,n,minimum,col,width):
            for size in range(n,minimum-1,-1):
                if font('Sans-Bold',size).getlength(text)<=width:
                    return txt(x,y,text,size,col,width)
            words=text.split()
            pairs=[(' '.join(words[:i]),' '.join(words[i:])) for i in range(1,len(words))]
            for size in range(n,minimum-1,-1):
                length=font('Sans-Bold',size).getlength
                candidates=[p for p in pairs if max(map(length,p))<=width]
                if candidates:
                    left,right=min(candidates,key=lambda p:abs(length(p[0])-length(p[1])))
                    txt(x,y-int(size*.60),left,size,col,width)
                    txt(x,y+int(size*.60),right,size,col,width)
                    return
            raise ValueError(text)
        txt(90,480,'İngilizcesi hangisi?',78,paper,842,'Serif-Bold')
        box(84,566,867,253,40,lilac)
        txt(130,618,topic,34,'#60498C',765)
        balanced(128,723,tr,60,49,ink,767)
        common=max(43,min(53,int(700*50/max(font('Sans-Bold',50).getlength(s) for s in (a,b)))))
        if common==43:common=51
        for i,(key,option) in enumerate((('A',a),('B',b))):
            cy=954+187*i
            txt(92,cy,key,78,yellow,90,'Serif-Bold')
            balanced(205,cy,option,common,43,paper,705)
            d.line((92,cy+94,921,cy+94),'#715A93',2)
        txt(92,1343,'Doğru cevap açıklamada.',52,mint,827)
        d.line((93,1415,920,1415),'#685687',6)
        return im
