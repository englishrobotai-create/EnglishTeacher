import torch, numpy as np, subprocess as sp, soundfile as sf, os
from huggingface_hub import snapshot_download
from omnivoice import OmniVoice
def decode(p):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','24000','-f','f32le','-']),dtype='<f4')
def record(lines):
    path=snapshot_download('k2-fsa/OmniVoice',revision='999c332499c708b116876ff5fe1aa5dd15f422ce',max_workers=2)
    torch.set_num_threads(min(4,os.cpu_count()))
    model=OmniVoice.from_pretrained(path,device_map='cpu',dtype=torch.float32)
    x=decode('webcam-lessons/2026-12-24-16.mp4')
    sf.write('anchor.wav',np.concatenate([x[round(a*24000):round(b*24000)] for a,b in [(6.21,7.81),(12.33,14.25),(18.58,20.12)]]),24000)
    prompt=model.create_voice_clone_prompt(ref_audio='anchor.wav',ref_text='I manage a small team. How do you manage your time? Did you manage to sleep?')
    torch.manual_seed(293987)
    waves=model.generate(lines,language='English',duration=[min(2.32,1.15+.17*len(s.split())) for s in lines],voice_clone_prompt=prompt,num_step=28,guidance_scale=2.5,denoise=True,postprocess_output=True)
    assert len(waves)==len(lines)
    for i,w in enumerate(waves):
        x=np.asarray(w,dtype=np.float32).reshape(-1)
        rms=np.sqrt(np.mean(np.pad(x,(0,-len(x)%240)).reshape(-1,240)**2,axis=1))
        idx=np.flatnonzero(rms>max(.001,rms.max()*.01))
        x=x[max(0,idx[0]*240-1440):(idx[-1]+1)*240+1680]
        assert .6*24000<len(x)<2.36*24000 and np.isfinite(x).all()
        sf.write(f'answer-{i}.wav',x,24000)
