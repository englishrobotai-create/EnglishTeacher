"""Instagram Story pair, Istanbul time. No writes without --schedule."""
from datetime import date, datetime, time, timedelta
from pathlib import Path
import argparse, os
import requests
from PIL import Image
import publish_lessons as app

ROOT=Path(__file__).resolve().parent
ZONE=app.ISTANBUL
SLOTS=('1000','2130')
REPO='englishrobotai-create/EnglishTeacher'
def plan(day,now,posts):
    if day!=now.date():raise ValueError("Only today's pair may be scheduled")
    todo=[]
    for idx,slot in enumerate(SLOTS):
        due=datetime.combine(day,time(int(slot[:2]),int(slot[2:])),ZONE)
        name=f'{day}-{slot}.jpg'
        exact=[p for p in posts if app.parse_due(p.get('dueAt'))==due]
        same=[p for p in posts if any(name in (a.get('source') or '') for a in p.get('assets') or [])]
        if same or exact:
            if len(exact)!=1 or exact!=same:raise ValueError(f'{slot}: occupied slot or duplicate, no write')
            p=exact[0]
            if (p['status'] not in {'scheduled','buffer','sent','sending'} or p.get('schedulingType')!='automatic'
                or (p.get('metadata') or {}).get('type')!='story'):
                raise ValueError(f'{slot}: review post, no write')
            if idx==0 and due<=now and p['status']!='sent':raise ValueError('Question not confirmed sent')
            print(slot,p['status'])
        elif due<=now+timedelta(minutes=10):
            raise ValueError(f'{slot}: too late. No late post')
        else:todo.append((slot,due,name))
    if len(todo)==1 and todo[0][0]=='1000':raise ValueError('Answer already exists without its question')
    return todo

def check_files(day):
    for slot in SLOTS:
        p=ROOT/'reply'/f'{day}-{slot}.jpg'
        with Image.open(p) as im:
            assert im.size==(1080,1920) and im.format=='JPEG'
            im.verify()
        assert p.stat().st_size<8000000
def select_slot(day,now,posts):
    # Publish the answer only after the question is confirmed sent.
    todo=plan(day,now,posts)
    if now.time()<time(10):
        return [job for job in todo if job[0]=='1000']
    if now.time()<time(18):
        return []
    return [job for job in todo if job[0]=='2130']
def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--schedule',action='store_true')
    ap.add_argument('--date',type=date.fromisoformat)
    args=ap.parse_args()
    now=datetime.now(ZONE)
    day=args.date or now.date()
    if day<date(2026,12,28):raise ValueError('Not started')
    check_files(day)
    if not args.schedule:
        print(day,'Story assets verified offline');return
    if os.getenv('GITHUB_REPOSITORY')!=REPO or os.getenv('GITHUB_REF')!='refs/heads/main':
        raise ValueError('Requires main branch of EnglishTeacher')
    sha=os.environ['GITHUB_SHA']
    app.POSTS=app.POSTS.replace('assets { source }','assets { source } metadata { ... on InstagramPostMetadata { type } }')
    org=app.verified_channels(partial=True)['instagram']
    def records():
        return list(app.day_posts('instagram',org,day))
    posts=records()
    if now.time()>=time(22):
        plan(day,now,posts)
        for slot in SLOTS:
            due=datetime.combine(day,time(int(slot[:2]),int(slot[2:])),ZONE)
            if not any(app.parse_due(p.get('dueAt'))==due and p['status']=='sent' for p in posts):
                raise ValueError(f'{slot}: delivery not confirmed')
        print(day,'Both Instagram Stories sent')
        return
    todo=select_slot(day,datetime.now(ZONE),posts)
    urls={}
    for slot,due,name in todo:
        url=f'https://raw.githubusercontent.com/{REPO}/{sha}/stories/reply/{name}'
        r=requests.get(url,timeout=(10,30))
        if not r.ok or 'image/jpeg' not in r.headers.get('Content-Type','') or r.content!=(ROOT/'reply'/name).read_bytes():
            raise ValueError('Public Story image failed verification')
        urls[slot]=url
    for slot,due,name in todo:
        if due<=datetime.now(ZONE)+timedelta(minutes=5):
            raise ValueError('Missed scheduling window')
        data=dict(channelId=app.CHANNELS['instagram'],text='',assets=[{'image':{'url':urls[slot]}}],
                  schedulingType='automatic',mode='customScheduled',dueAt=due.isoformat(),metadata={'instagram':{'type':'story','shouldShareToFeed':False}})
        result=app.buffer(app.MUTATION,{'input':data})['createPost']
        if not result.get('post'):raise RuntimeError(f"{slot} not scheduled: "+str(result.get('message','unknown')))
        p=result['post']
        if app.parse_due(p['dueAt'])!=due or p['status'] not in {'scheduled','buffer'} or p['schedulingType']!='automatic':
            raise ValueError('Unexpected result. Inspect Buffer before retrying.')
        print(day,slot,'Instagram Story scheduled',p['id'])
    if todo and select_slot(day,datetime.now(ZONE),records()):raise ValueError('Could not confirm the Story')
if __name__=='__main__':run()

