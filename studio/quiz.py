from PIL import Image,ImageOps,ImageDraw,ImageFont,ImageFilter
from pathlib import Path
import numpy as np, math,sys,subprocess,soundfile as sf
from functools import lru_cache
W,H=1080,1920
FPS=30
cream='#fff5e5';orange='#ffa347';ink='#331807';muted='#e1bda7';green='#90edaf';dark='#093b29'
import json
spec=json.loads(Path('request.json').read_text())
data=spec['data']
@lru_cache(None)
def font(n,s):
    name={'georgiab':'Serif-Bold','georgiaz':'Serif-BoldItalic','segoeui':'Sans'}.get(n,'Sans-Bold')
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVu'+name+'.ttf',s)
def txt(d,x,y,t,s,c=cream,f='segoeuib',a='lm',maxw=940):
    while font(f,s).getlength(t)>maxw:s-=1
    box=d.textbbox((x,y),t,font=font(f,s),anchor=a)
    assert box[0]>=65 and box[2]<=900 and box[1]>=260 and box[3]<=1480 and s>=32,(t,s,box)
    d.text((x,y),t,fill=c,font=font(f,s),anchor=a)
def rounded(d,box,r,c,line=None,w=2):d.rounded_rectangle(box,r,fill=c,outline=line,width=w)
def star(d,x,y,r,c):
    d.polygon([(x+math.sin(i*math.pi/4)*r*(.28 if i%2 else 1),y+math.cos(i*math.pi/4)*r*(.28 if i%2 else 1)) for i in range(8)],fill=c)
def art(i):
    im=Image.new('RGBA',(200,200))
    d=ImageDraw.Draw(im)
    d.ellipse((5,5,195,195),fill='#ffca80')
    face=ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf',109)
    d.text((100,99),spec['icons'][i],font=face,anchor='mm',embedded_color=True)
    return im.resize((189,189),Image.Resampling.LANCZOS)
arts=[art(i) for i in range(3)]
def background():
    y,x=np.mgrid[0:H,0:W];z=np.exp(-((x-890)/740)**2-((y-310)/710)**2)
    a=np.array([31,17,14])+z[:,:,None]*np.array([50,21,6])+np.random.default_rng(23).normal(0,1.25,(H,W,1))
    im=Image.fromarray(a.clip(0,255).astype('uint8'));d=ImageDraw.Draw(im)
    for r in range(236,620,24):d.arc((1090-r,-298-r,1090+r,-298+r),90,177,fill='#673319',width=2)
    for r in range(240,601,25):d.arc((-184-r,2100-r,-184+r,2100+r),270,350,fill='#472519',width=2)
    av=ImageOps.fit(Image.open('avatar.png').convert('RGB'),(82,82))
    mask=Image.new('L',(328,328));ImageDraw.Draw(mask).ellipse((0,0,327,327),fill=255)
    d.ellipse((402,303,492,393),fill=orange);im.paste(av,(406,307),mask.resize((82,82),Image.Resampling.LANCZOS))
    txt(d,512,347,'Daily English',40)
    return im
base=background()
def header(im,i):
    d=ImageDraw.Draw(im)
    for j in range(3):rounded(d,(785+j*64,339,837+j*64,353),7,orange if i>=j else '#875239')
    txt(d,75,484,'İngilizce',76,cream,'georgiab');x=75+font('georgiab',76).getlength('İngilizce')+22
    txt(d,x,484,'Testi',76,orange,'georgiaz')
    txt(d,886,479,f'0{i+1} / 03',39,muted,'seguisb','rm')
@lru_cache(None)
def scene(i,reveal):
    im=base.copy();header(im,i);d=ImageDraw.Draw(im)
    level,diff,lines,opts,ans,term,tr=data[i]
    rounded(d,(72,551,928,830),46,'#ffb359')
    rounded(d,(117,575,203,631),17,ink)
    txt(d,160,601,level,33,'#ffcb85','segoeuib','mm')
    txt(d,223,601,diff,37,ink)
    for k,t in enumerate(lines):txt(d,114,722+(k-(len(lines)-1)/2)*76,t,78,ink,'seguibl',maxw=608)
    im.paste(arts[i],(710,594),arts[i])
    for j,t in enumerate(opts):
        good=reveal and j==ans;y=850+j*148
        bg=green if good else ('#30201b' if reveal else '#40291f')
        rounded(d,(72,y,928,y+130),33,bg,green if good else ('#513429' if reveal else '#85513a'),3)
        d.ellipse((110,y+30,190,y+110),fill=dark if good else '#623c28')
        txt(d,150,y+68,'ABC'[j],43,green if good else '#ffba68','segoeuib','mm')
        txt(d,220,y+67,t,[62,55,56][i],dark if good else ('#b59b8e' if reveal else cream),'seguisb',maxw=590)
        if good:d.line([(822,y+71),(839,y+88),(875,y+48)],fill=dark,width=11,joint='curve')
    if reveal:
        txt(d,84,1355,term,52,green,'georgiaz',maxw=641)
        txt(d,84,1433,tr,50,cream,'seguisb',maxw=641)
    return im
def endcard():
    im=base.copy();d=ImageDraw.Draw(im)
    txt(d,78,489,'3’te kaç yaptın?',95,cream,'georgiab',maxw=801)
    txt(d,82,591,spec['cta'],55,orange,'seguisb',maxw=799)
    for i,(_,_,_,_,ans,term,tr) in enumerate(data):
        y=702+i*238
        rounded(d,(72,y,928,y+207),36,'#40291f','#77452e',2)
        badge=arts[i].resize((135,135),Image.Resampling.LANCZOS)
        im.paste(badge,(95,y+36),badge)
        txt(d,250,y+65,term,50,orange,'georgiaz',maxw=535)
        txt(d,250,y+139,tr,48,cream,'seguisb',maxw=535)
        d.ellipse((807,y+65,884,y+142),fill=green)
        txt(d,846,y+102,'ABC'[ans],41,dark,'segoeuib','mm')
    return im
end=endcard()
def frame(k):
    if k>=810:return end
    i,j=divmod(k,270)
    im=scene(i,j>=180).copy();d=ImageDraw.Draw(im)
    if j<180:
        t=6-j//30
        d.ellipse((83,1321,199,1437),outline='#6c422f',width=9)
        d.arc((83,1321,199,1437),-90,270-j*2,fill=orange,width=9)
        txt(d,141,1375,str(t),60,cream,'segoeuib','mm')
        txt(d,238,1350,'Hangisi doğru?',46)
        rounded(d,(242,1401,868,1416),8,'#6b4231')
        rounded(d,(242,1401,242+round(626*(180-j)/180),1416),8,orange)
    else:
        for m,height in enumerate([16,34,55,30,68,44,22]):
            h=round(9+height*(.62+.37*math.sin(j*.48+m*1.3))*max(0,min(1,(j-181)/9,(256-j)/16)))
            rounded(d,(753+18*m,1393-h//2,762+18*m,1393+h//2),4,green)
    if j>=262:
        nxt=frame((i+1)*270)
        h=round(H*(.5-.5*math.cos(math.pi*(j-261)/8)))
        im.paste(nxt.crop((0,0,W,h)),(0,0))
        d.rectangle((0,h-9,W,h),fill=orange)
    return im
def mix():
    sr=48000;out=np.zeros(sr*30)
    def add(t,x):
        p=round(t*sr);out[p:p+len(x)]+=x
    def click(t,hz,amp,decay):
        x=np.arange(round(sr*decay*6))/sr
        add(t,amp*(np.sin(2*np.pi*hz*x)+.20*np.sin(2*np.pi*hz*2.02*x))*np.exp(-x/decay)*(1-np.exp(-x/.0015)))
    for i in range(3):
        start=9*i
        for sec in range(6):click(start+sec,750+sec*28,.082,.024)
        click(start+6,1220,.112,.098);click(start+6.055,1828,.066,.092)
        v,s=sf.read(f'answer-{i}.wav');assert s==24000 and len(v)/s<2.48
        v=v/np.sqrt(np.mean(v**2))*.104
        add(start+6.39,np.interp(np.arange(2*len(v))/2,np.arange(len(v)),v))
    click(27,1220,.10,.13);click(27.07,1828,.075,.14)
    sf.write('mix.wav',out,sr)
def grid_preview(source):
    views=[('Instagram',240,1680),('TikTok',240,1680),('YouTube Shorts',0,1920),('Facebook Reels',27,1893),('Kare',420,1500),('Facebook Videos',636,1284)]
    sheet=Image.new('RGB',(1512,514),'#f3eee6')
    draw=ImageDraw.Draw(sheet)
    for j,(label,top,bottom) in enumerate(views):
        x=126+252*j
        draw.text((x,24),label,font=font('segoeuib',21),fill=ink,anchor='mm')
        draw.text((x,53),f'1080 × {bottom-top}',font=font('segoeui',18),fill=ink,anchor='mm')
        tile=source.crop((0,top,1080,bottom)).resize((234,round((bottom-top)*234/1080)),Image.Resampling.LANCZOS)
        sheet.paste(tile,(x-117,286-tile.height//2))
    return sheet
if __name__=='__main__':
    grid_preview(frame(12)).save('profile-grid.png')
    for k in (0,206,292,498,580,751,849):
        frame(k).resize((405,720),Image.Resampling.LANCZOS).save(f'check-{k}.png')
    if 'render' in sys.argv:
        mix()
        cmd=['ffmpeg','-loglevel','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r','30','-i','pipe:0','-i','mix.wav','-c:v','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-af','loudnorm=I=-16:TP=-1.5:LRA=7','-ar','48000','-c:a','aac','-b:a','160k','-movflags','+faststart','raw.mp4']
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
            for k in range(900):p.stdin.write(frame(k).tobytes())
            p.stdin.close();assert p.wait()==0

