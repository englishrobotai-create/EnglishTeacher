"""Single Daily English Facebook pilot. Never repost or publish immediately."""
from datetime import date,datetime,timezone
import os,time,sys
from facebook_draft import GRAPH,call
import publish_lessons as p

DAY=date(2027,1,3)
DUE=p.due_at(DAY,10)
def epoch(value):
    return int(value) if str(value).isdecimal() else int(p.parse_due(value).timestamp())

def check_page():
    page=os.environ['DAILY_ENGLISH_FB_PAGE_ID']
    me=call(GRAPH+'me?fields=id,name')
    if not page.isdecimal() or (me.get('id'),me.get('name'))!=(page,'Daily English'):
        raise RuntimeError('Wrong page')
    return page

def verify(vid,caption):
    check_page()
    if not vid.isdecimal():raise ValueError('Invalid id')
    v=call(GRAPH+vid+'?fields=id,description,published,status')
    if v['id']!=vid or v.get('description','').strip()!=caption.strip():return 'MISMATCH'
    if v.get('published') is True:
        return 'SENT' if datetime.now(timezone.utc)>=DUE else 'EARLY'
    pending=call(GRAPH+'me/scheduled_posts?fields=id,message,scheduled_publish_time&limit=100')
    matches=[post for post in pending['data'] if epoch(post['scheduled_publish_time'])==int(DUE.timestamp())]
    if v.get('published') is not False or len(matches)!=1 or matches[0].get('message','').strip()!=caption.strip():
        return 'UNVERIFIED'
    if time.time()>DUE.timestamp()+600:return 'OVERDUE'
    return 'SCHEDULED' if v['status']['video_status']=='ready' else 'PROCESSING'

def schedule():
    if datetime.now(p.ISTANBUL).date()!=date(2027,1,2) or datetime.now(p.ISTANBUL).hour>=18:
        raise SystemExit('One-time pilot window closed')
    lesson,video=p.load_lesson(DAY,10)
    caption=lesson['captions']['facebook']
    org=p.verified_channels(partial=True)['facebook']
    for post in p.day_posts('facebook',org,DAY):
        if p.parse_due(post['dueAt'])==DUE or post['text'].strip()==caption.strip():
            raise SystemExit('Buffer slot already occupied. No change.')
    page=check_page()
    pending=call(GRAPH+page+'/scheduled_posts?fields=id,message,scheduled_publish_time&limit=100')
    if pending.get('paging',{}).get('next'):raise SystemExit('Incomplete scheduled posts list')
    for post in pending['data']:
        if epoch(post['scheduled_publish_time'])==int(DUE.timestamp()) or post.get('message','').strip()==caption.strip():
            raise SystemExit('Meta slot already occupied. No change.')
    print('Daily English: Buffer and Meta slot clear',flush=True)
    endpoint=GRAPH+page+'/video_reels'
    body=video.read_bytes()
    session=call(endpoint,{'upload_phase':'start'})
    vid=str(session['video_id'])
    upload='https://rupload.facebook.com/video-upload/v27.0/'+vid
    if not vid.isdecimal() or session['upload_url']!=upload:raise SystemExit('Invalid upload target')
    print('Pilot video',vid,flush=True)
    if call(upload,body,raw=True).get('success') is not True:raise SystemExit('Upload not confirmed')
    if call(endpoint,{'upload_phase':'finish','video_id':vid,'video_state':'SCHEDULED',
                      'scheduled_publish_time':int(DUE.timestamp()),'description':caption}).get('success') is not True:
        raise SystemExit('Scheduling not confirmed. Do not repeat.')
    print('Accepted by Meta',vid,flush=True)
    for _ in range(15):
        time.sleep(6)
        try:status=verify(vid,caption)
        except (ValueError,AttributeError,KeyError):status='UNVERIFIED'
        print(vid,status,flush=True)
        if status=='SCHEDULED':return
    raise SystemExit('Inspect existing video. Do not retry.')
if __name__=='__main__':schedule()
