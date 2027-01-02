from pathlib import Path
from datetime import date
import re,sys,json,shutil,hashlib,subprocess as sp
from PIL import Image,ImageDraw
import soundfile as sf
from synth import record,decode
import render,mix

def run(*args):
    sp.run(args,check=True)

root=Path.cwd()
out=root/'output'
out.mkdir()
changed=sp.check_output(['git','diff','--name-only','HEAD^','HEAD'],text=True).splitlines()
probe='studio/probe.txt' in changed
jobs=[p for p in changed if re.fullmatch(r'studio/requests/\d{4}-\d\d-\d\d-(10|20)\.json',p)]
if probe: jobs=['studio/demo-20.json','studio/demo-10.json']
assert 1<=len(jobs)<=2
for job in jobs:
    spec=json.loads(Path(job).read_text())
    day=date.fromisoformat(spec['day'])
    h=int(job[-7:-5])
    name=f'{day}-{h}'
    assert probe or Path(job).stem==name
    dest=Path('quiz-lessons' if h==20 else 'morning-ab')
    movie=dest/(name+'.mp4')
    meta=movie.with_suffix('.json')
    if not probe:assert not movie.exists() and not meta.exists()
    if h==20:
        rows=spec['data']
        assert [r[0] for r in rows]==['A2','B1','B2'] and sorted(r[4] for r in rows)==[0,1,2]
        assert len(spec['icons'])==3 and len(spec['cta'])<=32
        for lvl,diff,lines,opts,ans,term,tr in rows:
            assert len(opts)==len(set(opts))==3 and 1<=len(lines)<=2
            assert all(0<len(s)<=26 for s in opts) and all(0<len(s)<=16 for s in lines)
            assert len(term)<=21 and len(tr)<=23
        answers=[r[3][r[4]] for r in rows]
        data={k:spec[k] for k in ('phrase','translation','youtube_title','captions')}
        data.update(cover_offset_ms=400,questions=rows,examples=[dict(english=a,turkish=' '.join(r[2])) for a,r in zip(answers,rows)])
        shutil.copy(job,'request.json')
        run('ffmpeg','-v','error','-i','quiz-lessons/2027-01-02-20.mp4','-vf','crop=82:82:406:306','-frames:v','1','avatar.png')
        run(sys.executable,'studio/quiz.py')
        record(answers)
        run(sys.executable,'studio/quiz.py','render')
        run(sys.executable,'studio/quiet.py','raw.mp4',str(movie))
        shutil.copy('profile-grid.png',out)
    else:
        data=spec.copy()
        topic=data.pop('topic')
        opts=data['choices']
        lines=[s[3:] for s in opts]
        render.render([topic,data['translation'],*lines,data['key'],data['explanation']],day,mode='ab').save('card.png')
        run('ffmpeg','-v','error','-loop','1','-i','card.png','-t','10','-r','30','-pix_fmt','yuv420p','master.mp4')
        im=Image.new('RGBA',(35,144))
        ImageDraw.Draw(im).rounded_rectangle((15,4,24,140),4,fill='#93F3CE')
        im.save('reading.png')
        x=decode('morning-ab/2027-01-02-10.mp4')
        record(lines)
        for i,k in enumerate('AB'):
            sf.write(k+'-paced.wav',x[(2+3*i)*24000:(5+3*i)*24000],24000)
            shutil.copy(f'answer-{i}.wav',k+'-1.wav')
            Path(k+'-1.txt').write_text(lines[i])
        cues=mix.sound(root,data,[1,1])
        shutil.copy(mix.render(root,root/'master.mp4',data,cues),movie)
        data.update(sha256=mix.digest(movie),narration=dict(version='en-AB-v1',choices=opts))
    meta.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    run(sys.executable,'publish_lessons.py','validate','--date',str(day),'--hour',str(h))
    shutil.copy(meta,out)
    shutil.copy(movie,out)
