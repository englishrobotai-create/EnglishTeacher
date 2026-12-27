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
TRIAL=date(2026,12,28)
BACKUP='6b317e637b4f623d929c3fa7'
TRIAL_ASSET='native-poll/2026-12-28-2130.jpg'

def asset_url(sha,path):
    url=f'https://raw.githubusercontent.com/{REPO}/{sha}/stories/{path}'
    r=requests.get(url,timeout=(10,30))
    if not r.ok or 'image/jpeg' not in r.headers.get('Content-Type','') or r.content!=(ROOT/path).read_bytes():
        raise ValueError('Public Story image failed verification')
    return url

def trial_plan(now,posts,mode,records,sha):
    # The pre-existing pair stays scheduled unless the Instagram draft is ready.
    if now.date()!=TRIAL:
        if mode:raise ValueError('Poll trial date mismatch')
        return None
    morning=datetime.combine(TRIAL,time(10),ZONE)
    evening=datetime.combine(TRIAL,time(21,30),ZONE)
    def match(items,due,suffix):
        return [p for p in items if app.parse_due(p.get('dueAt'))==due or
                any(suffix in (a.get('source') or '') for a in p.get('assets') or [])]
    def source(p):
        assets=p.get('assets') or []
        return (assets[0].get('source') or '') if len(assets)==1 else ''
    def valid(p,due):
        return (p['status'] in {'scheduled','buffer'} and p.get('schedulingType')=='automatic'
                and app.parse_due(p.get('dueAt'))==due and (p.get('metadata') or {}).get('type')=='story')
    am_name=f'{TRIAL}-1000.jpg'
    pm_name=f'{TRIAL}-2130.jpg'
    am=match(posts,morning,am_name)
    pm=match(posts,evening,pm_name)
    if mode in ('poll-check','poll-reserve'):
        if now>=morning or len(am)!=1 or pm or am[0]['id']!=BACKUP or not valid(am[0],morning):
            raise ValueError('No unique scheduled backup. Do not publish manually.')
        url=source(am[0])
        if not (url.startswith(f'https://raw.githubusercontent.com/{REPO}/') and url.endswith('/stories/reply/'+am_name)):
            raise ValueError('Unexpected original Story asset')
        asset_url(sha,TRIAL_ASSET)
        if mode=='poll-check':
            print('POLL_CHECK_OK: original 10:00 Story scheduled, no evening duplicate, coffee answer ready')
            return []
        if not time(9,47)<=datetime.now(ZONE).time()<time(9,58) or datetime.now(ZONE).date()!=TRIAL:
            raise ValueError('Outside poll reservation window')
        result=app.buffer(app.MOVE_POST,{'input':{'id':BACKUP,'saveToDraft':True}})['editPost']
        p=result.get('post') or {}
        if (p.get('status')!='draft' or p.get('id')!=BACKUP or p.get('channelId')!=app.CHANNELS['instagram']
            or match(records(),morning,am_name)):
            raise ValueError('Backup not verified in drafts. Do not publish manually.')
        print('POLL_RESERVED: original Story moved to drafts and 10:00 free')
        return []
    if mode=='poll-sent' and (am or not morning<=now<evening-timedelta(minutes=10)):
        raise ValueError('Invalid time or competing morning post')
    if pm and any('/stories/'+TRIAL_ASSET in source(p) for p in pm):
        if (am or len(pm)!=1 or not source(pm[0]).endswith('/stories/'+TRIAL_ASSET)
            or app.parse_due(pm[0].get('dueAt'))!=evening or pm[0]['schedulingType']!='automatic'
            or (pm[0].get('metadata') or {}).get('type')!='story'
            or pm[0]['status'] not in ({'sent'} if now.hour>=22 else {'scheduled','buffer','sending','sent'})):
            raise ValueError('Review native poll answer')
        print('POLL_ANSWER_OK',pm[0]['status'])
        return []
    if mode=='poll-sent':
        # Manually dispatched only after the live Instagram poll is observed.
        if pm:raise ValueError('Evening slot occupied')
        return [('2130',evening,TRIAL_ASSET)]
    if not am and now.time()>=time(9,47):
        if now<morning:return []
        raise ValueError('Await verified native poll and answer. No automatic fallback after reservation.')
    return None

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
    ap.add_argument('--trial',choices=['poll-check','poll-reserve','poll-sent'])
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
    if args.trial and os.getenv('GITHUB_EVENT_NAME') not in {'workflow_dispatch','push'}:
        raise ValueError('Explicit operator action required')
    pilot=trial_plan(now,posts,args.trial,records,sha) if day==now.date() else None
    if pilot==[]:return
    if now.time()>=time(22):
        plan(day,now,posts)
        for slot in SLOTS:
            due=datetime.combine(day,time(int(slot[:2]),int(slot[2:])),ZONE)
            if not any(app.parse_due(p.get('dueAt'))==due and p['status']=='sent' for p in posts):
                raise ValueError(f'{slot}: delivery not confirmed')
        print(day,'Both Instagram Stories sent')
        return
    todo=pilot if pilot is not None else select_slot(day,datetime.now(ZONE),posts)
    urls={}
    for slot,due,name in todo:
        urls[slot]=asset_url(sha,name if pilot else 'reply/'+name)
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
    if todo:
        follow=records()
        check=trial_plan(datetime.now(ZONE),follow,None,records,sha) if pilot else select_slot(day,datetime.now(ZONE),follow)
        if check!=[]:raise ValueError('Could not confirm the Story')
if __name__=='__main__':run()
