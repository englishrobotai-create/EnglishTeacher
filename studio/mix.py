"""Join reviewed speech with local A/B masters for the 10:00 slot only."""
import argparse, hashlib, json, subprocess
from pathlib import Path
from datetime import date, timedelta
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

ROOT = Path(__file__).resolve().parent
EXAMPLE = Path.cwd()
SR = 48000
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def measure(p):
    result = subprocess.run(['ffmpeg','-nostdin','-hide_banner','-i',str(p),'-vn','-af',
        'loudnorm=I=-16:TP=-2:LRA=7:print_format=json','-f','null','-'],
        capture_output=True,check=True,encoding='utf8',errors='replace')
    stats,_ = json.JSONDecoder().raw_decode(result.stderr[result.stderr.rindex('{'):])
    return float(stats['input_i']),float(stats['input_tp'])

def track(p):
    audio,hz=sf.read(p)
    if audio.ndim!=1 or not np.isfinite(audio).all(): raise ValueError(p)
    return resample_poly(audio,SR,hz) if hz!=SR else audio

def read_option(work,choice,seed):
    label,line = choice.split(') ',1)
    path=work/f'{label}-{seed}.wav'
    if path.with_suffix('.txt').read_text(encoding='utf8')!=line:raise ValueError(choice)
    reference=track(EXAMPLE/f'{label}-paced.wav')
    x=track(path)
    if not .67*SR<len(x)<2.36*SR:raise ValueError(f'New take required: {path} ({len(x)/SR:.2f}s)')
    # Match the approved voice level and retain the reference reading of the letter.
    def level(z):
        rms=np.sqrt(np.mean(np.pad(z,(0,-len(z)%960)).reshape(-1,960)**2,axis=1))
        active=rms[rms>rms.max()*.05]
        if len(active)<22 or max(active)<.006:raise ValueError(path)
        return np.sqrt(np.mean(active**2))
    x=(x-x.mean())*(level(reference[int(.82*SR):])/level(x))
    fade=np.linspace(0,1,240)**2
    x[:240]*=fade
    x[-240:]*=fade[::-1]
    intro=reference[:int(.45*SR)].copy()
    intro[-240:]*=fade[::-1]
    start=min(round(.77*SR),round(2.92*SR)-len(x))
    z=np.concatenate([intro,np.zeros(start-len(intro)),x])
    tmp=work/f'{label}-cue.wav'
    sf.write(tmp,z,SR,subtype='FLOAT')
    gain=-16.5-measure(tmp)[0]
    return z*10**(gain/20)

def sound(work,data,seeds):
    mix=np.zeros(10*SR)
    cues=[]
    for n,(t,choice) in enumerate(zip((2,5),data['choices'])):
        x=read_option(work,choice,seeds[n])
        mix[t*SR:t*SR+len(x)]=x
        cues.append((t,len(x)/SR))
    # Soft knee only on unusually loud transients, never change the reading speed.
    mag=abs(mix)
    mix=np.sign(mix)*np.where(mag>.56,.56+.16*np.tanh((mag-.56)/.16),mag)
    path=work/'mix.wav'
    sf.write(path,np.column_stack([mix,mix]),SR,subtype='PCM_24')
    loud,peak=measure(path)
    gain=min(-16.5-loud,-2.2-peak)
    if not np.isfinite(gain): raise ValueError(path)
    sf.write(path,np.column_stack([mix,mix])*10**(gain/20),SR,subtype='PCM_24')
    return cues

def render(work,master,data,cues):
    fx=['[1:v]format=rgba,split=2[aa][bb]']
    prev='0:v'
    for i,(start,duration) in enumerate(cues):
        src=['aa','bb'][i]
        fadeoff=start+min(2.85,duration+.06)
        fx.append(f'[{src}]fade=in:st={start-.09:.3f}:d=0.13:alpha=1,fade=out:st={fadeoff:.3f}:d=0.14:alpha=1[f{i}]')
        fx.append(f'[{prev}][f{i}]overlay=x=48:y={880+188*i}:format=auto:shortest=1[v{i}]')
        prev=f'v{i}'
    fx.append('[v1]format=yuv420p[final]')
    tmp=work/'preview.mp4'
    subprocess.run(['ffmpeg','-nostdin','-y','-loglevel','error','-i',str(master),
        '-loop','1','-framerate','30','-i',str(EXAMPLE/'reading.png'),'-i',str(work/'mix.wav'),
        '-filter_complex',';'.join(fx),'-map','[final]','-map','2:a','-c:a','aac','-b:a','192k',
        '-c:v','libx264','-threads','4','-preset','fast','-crf','16','-g','150',
        '-movflags','+faststart','-t','10','-metadata','title=Daily English | '+data['translation'],
        '-metadata','comment=AI-generated English narration.','-f','mp4',str(tmp)],check=True)
    loud,peak=measure(tmp)
    if not (-18.8<=loud<=-15 and peak<=-1.25):raise ValueError((tmp,loud,peak))
    decoded=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(tmp),
        '-vn','-ac','1','-ar',str(SR),'-f','f32le','-'])
    y=np.frombuffer(decoded,dtype='<f4')
    for t in (2,5):
        for lo,hi in ((t,t+.45),(t+.8,t+2.94)):
            if np.linalg.norm(y[round(lo*SR):round(hi*SR)])<3:raise ValueError(('missing speech',tmp,t))
    if max(abs(y[:SR]),default=1)>.001 or max(abs(y[8*SR:]),default=1)>.001:raise ValueError(tmp)
    print(data['day'],loud,'LUFS',peak,'dBTP',tmp.stat().st_size,flush=True)
    return tmp

