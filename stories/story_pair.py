"""Native poll mode. Check the old Buffer slots. Never create or publish a post."""
import argparse, os
from datetime import date, datetime, time
import publish_lessons as app

REPO='englishrobotai-create/EnglishTeacher'
CHANNEL='6b0d77f68541f09ecbf5e9a5'
BACKUP='6b317e637b4f623d929c3fa7'
DAY=date(2026,12,28)
ZONE=app.ISTANBUL

def slots(day,posts):
    dates={datetime.combine(day,t,ZONE) for t in (time(10),time(21,30))}
    def relevant(p):
        return (p['id']==BACKUP or app.parse_due(p.get('dueAt')) in dates or
                any(f'/stories/{folder}/{day}-{slot}.jpg' in (asset.get('source') or '')
                    for asset in p.get('assets') or [] for slot in ('1000','2130')
                    for folder in ('reply','native-poll')))
    return [p for p in posts if p.get('status')!='draft' and relevant(p)]

def check(now,records,retire=False):
    day=now.date()
    current=slots(day,records())
    if not current:
        print('POLL_QUEUE_CLEAR: no active Buffer entries at 10:00 or 21:30')
        return
    if not retire or day!=DAY or now.time()>=time(9,45) or len(current)!=1:
        raise ValueError('Unexpected Story slot. No edit.')
    p=current[0]
    assets=p.get('assets') or []
    url=(assets[0].get('source') or '') if len(assets)==1 else ''
    if not (p['id']==BACKUP and app.parse_due(p.get('dueAt'))==datetime.combine(DAY,time(10),ZONE)
        and p.get('schedulingType')=='automatic' and p.get('status') in ('buffer','scheduled')
        and (p.get('metadata') or {}).get('type')=='story' and not (p.get('text') or '').strip()
        and url.startswith(f'https://raw.githubusercontent.com/{REPO}/')
        and url.endswith('/stories/reply/2026-12-28-1000.jpg')):
        raise ValueError('Not the known fallback. No edit.')
    moved=app.buffer(app.MOVE_POST,{'input':{'id':BACKUP,'saveToDraft':True}})['editPost']
    saved=moved.get('post') or {}
    if saved.get('status')!='draft' or saved.get('id')!=BACKUP or saved.get('channelId')!=CHANNEL:
        raise ValueError('Draft result unconfirmed: '+str(moved.get('message','check queue')))
    if slots(day,records()):
        raise ValueError('Verify duplicate manually')
    print('POLL_BACKUP_DRAFT: old morning question in drafts')
    print('POLL_QUEUE_CLEAR: no active Buffer entries at 10:00 or 21:30')

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--retire-backup',action='store_true')
    arg=cli.parse_args()
    if (os.getenv('GITHUB_REPOSITORY')!=REPO or os.getenv('GITHUB_REF')!='refs/heads/main'
            or app.CHANNELS['instagram']!=CHANNEL):
        raise ValueError('Requires EnglishTeacher main')
    if arg.retire_backup and os.getenv('GITHUB_EVENT_NAME')!='push':
        raise ValueError('One-time migration requires explicit main push')
    app.POSTS=app.POSTS.replace('assets { source }','assets { source } metadata { ... on InstagramPostMetadata { type } }')
    org=app.verified_channels(partial=True)['instagram']
    now=datetime.now(ZONE)
    check(now,lambda:list(app.day_posts('instagram',org,now.date())),arg.retire_backup)
