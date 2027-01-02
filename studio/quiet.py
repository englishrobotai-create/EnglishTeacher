from pathlib import Path
import subprocess as sp
import soundfile as sf
import numpy as np, sys
source=sys.argv[1]
target=sys.argv[2]
sr=48000
def decode(p):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',p,'-vn','-ar',str(sr),'-ac','1','-f','f32le','pipe:1']),dtype=np.float32)[:sr*30].copy()
x=decode(source)
assert len(x)==sr*30
for i in [0,9,18]:
    for j in range(6):
        k=(i+j)*sr
        part=x[k:k+sr//2]
        part*=min(10**(-18/20),.014/np.max(np.abs(part)))
sf.write('quiet-mix.wav',x,sr,subtype='PCM_24')
sp.run(['ffmpeg','-n','-v','error','-i',source,'-i','quiet-mix.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',target],check=True)
y=decode(target)
for i in [0,9,18]:
    peak=np.max(abs(y[i*sr:(i+5)*sr+sr//2]))
    assert .002<peak<.021
    print('tick dB',20*np.log10(peak))

