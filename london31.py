from datetime import date, datetime, timedelta
import hashlib,os,time,requests
import publish_lessons as p
day=date(2026,12,31)
due=p.due_at(day,21)
assert datetime.now(p.ISTANBUL).date()==day and datetime.now(p.ISTANBUL)+timedelta(minutes=10)<due
assert os.environ['GITHUB_REPOSITORY']=='englishrobotai-create/EnglishTeacher'
url="https://raw.githubusercontent.com/englishrobotai-create/EnglishTeacher/"+os.environ['GITHUB_SHA']+"/special/london-2027-31.mp4"
digest='52f5ffe0da8947dd51a9686b68ffb9569701d8d180fd8c08e0ebf6e2576e9580'
def verify(url):
    r=requests.get(url,timeout=65)
    assert r.ok and hashlib.sha256(r.content).hexdigest()==digest
verify(url)
targets={'facebook':'6b3618b1bb0f54f22dc3ab64','instagram':'6b3618b00ddb17bb3e5313d9','tiktok':'6b3618b06fcef7f14c6fb37b'}
org=p.verified_channels(partial=True)
def read(service):
    records=[x for x in p.day_posts(service,org[service],day,mode="cover") if p.parse_due(x['dueAt'])==due]
    assert len(records)==1
    post=records[0]
    assert post['id']==targets[service] and post['status'] in ('buffer','scheduled') and post['schedulingType']=='automatic'
    assert post['text'].startswith('Happy New Year from London!') and len(post['assets'])==1
    return post
def offset(post):
    return (post['assets'][0].get('video') or {}).get('thumbnailOffset')
def apply(service):
    old=read(service)
    src=p.lesson_source(old)
    print('before',service,offset(old),flush=True)
    previous=hashlib.sha256(requests.get(src,timeout=65).content).hexdigest()
    if previous!=digest:
        assert previous==('e3f95166fdd9389d23277debdf9b354aa2da85fe0bce5d35ace97d1f7fd9c5db' if service!='facebook' else 'e971ca3364419ce25cc338e17c80e78333ea975a76a0209df037427a408128e0')
        metadata={'thumbnailOffset':250} if service!='facebook' else {}
        title=(old['assets'][0].get('video') or {}).get('title')
        if title: metadata['title']=title
        payload={'id':old['id'],'assets':[{'video':{'url':url,'metadata':metadata}}]}
        if not metadata: del payload["assets"][0]["video"]["metadata"]
        result=p.buffer(p.EDIT_COVER,{'input':payload})['editPost']
        if not result.get('post'): raise RuntimeError(result.get('message','error')[:130])
        post=result['post']
        assert post['channelId']==p.CHANNELS[service] and p.check_post(post,due,old['text'],False)==old['id']
        print('saved',service,offset(post),flush=True)
    time.sleep(6)
    new=read(service)
    assert new['text']==old['text'] and (service=='facebook' or offset(new)==250)
    verify(p.lesson_source(new))
    print('VERIFIED',service,new['id'],offset(new),new['status'],new['dueAt'],flush=True)
errors=[]
for s in targets:
    try: apply(s)
    except Exception as exc:
        import traceback
        print('CHECK',s,type(exc).__name__,traceback.extract_tb(exc.__traceback__)[-1].lineno, str(exc)[:130] if isinstance(exc,RuntimeError) else '')
        errors.append(s)
if errors: raise SystemExit('Check '+str(errors))
