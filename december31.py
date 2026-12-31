"""Approved Dec 31 one-time deliveries. No updates or retries of existing posts."""
import hashlib,os,time
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import publish_lessons as p, youtube_lessons as y

today=date(2026,12,31)
now=lambda:datetime.now(p.ISTANBUL)
if now().date()!=today or os.environ['GITHUB_RUN_ATTEMPT']!='1': raise SystemExit('Outside original run')
text="Happy New Year from London! 🇬🇧✨\n\n2027 sana sağlık, bol kahkaha ve sevdiklerinle geçirecek zaman getirsin. Bu yıl İngilizce kurduğun ilk cümleyi hatırlıyor musun?\n\nI’m so proud of you. 💛 Seninle gurur duyuyorum.\n\nYapay zekâ ile hazırlanmış yılbaşı özel videosu.\n#HappyNewYear #2027 #İngilizceÖğren #DailyEnglish"
errors=[]
def run(day,slot,hr,minute,services):
    due=now().replace(hour=hr,minute=minute,second=0,microsecond=0).astimezone(timezone.utc)
    if slot==21:
        path=p.ROOT / Path("special/2026-12-31-21.mp4")
        assert hashlib.sha256(path.read_bytes()).hexdigest()=='e971ca3364419ce25cc338e17c80e78333ea975a76a0209df037427a408128e0'
        lesson=dict(youtube_title="Happy New Year from London! ✨ Londra’dan mutlu yıllar | 2027 #Shorts",captions=dict.fromkeys([*p.CHANNELS,'youtube'],text))
    else:
        lesson,path=p.load_lesson(day,17 if slot==13 else slot)
    title=lesson['youtube_title']
    digest='sha256-'+hashlib.sha256(path.read_bytes()).hexdigest()
    marker=f'englishteacher-{day}-{slot}'
    url=None
    for service in services:
        try:
            caption=lesson['captions'][service]
            if service=='youtube':
                cred,expected=y.channel_credentials()
                api=y.build('youtube','v3',credentials=cred,cache_discovery=False)
                ch=y.channel_info(api,expected)
                assert ch['id']=='UCn59OQGyIixTod-kPc1OEkA'
                if y.find_lesson(api,ch,day,slot,title): raise ValueError('existing')
                ids=[i['contentDetails']['videoId'] for i in api.playlistItems().list(part='contentDetails',playlistId=ch['contentDetails']['relatedPlaylists']['uploads'],maxResults=50).execute()['items']]
                for v in api.videos().list(part='snippet,status',id=','.join(ids)).execute()['items']:
                    if digest in v['snippet'].get('tags',[]) or v['snippet']['title']==title or p.parse_due(v['status'].get('publishAt'))==due: raise ValueError('occupied')
                assert due>now()+timedelta(minutes=5)
                body={'snippet':{'title':title,'description':caption,'categoryId':'27','tags':[marker,digest]},'status':{'privacyStatus':'private','publishAt':due.isoformat(),'selfDeclaredMadeForKids':False,'containsSyntheticMedia':slot==21}}
                vid=api.videos().insert(part='snippet,status',body=body,notifySubscribers=False,media_body=y.MediaFileUpload(str(path),mimetype='video/mp4',resumable=True)).execute(num_retries=0)['id']
                print('accepted',day,slot,service,vid,flush=True)
                for _ in range(10):
                    time.sleep(3)
                    items=api.videos().list(part='snippet,status',id=vid).execute()['items']
                    if items and items[0]['status']['uploadStatus']=='processed': break
                v=items[0]
                assert v['snippet']['channelId']==expected and digest in v['snippet']['tags'] and v['status']['privacyStatus']=='private' and p.parse_due(v['status']['publishAt'])==due and v['status']['uploadStatus'] in ('processed','uploaded')
            else:
                org=p.verified_channels(partial=True)[service]
                for d in {day,today,today-timedelta(days=1)}:
                    for post in p.day_posts(service,org,d):
                        if post['text'].strip()==caption.strip() or path.name in p.lesson_source(post) or p.parse_due(post['dueAt']) in (due,p.due_at(day,slot)): raise ValueError('occupied')
                if url is None:
                    import requests
                    url="https://raw.githubusercontent.com/englishrobotai-create/EnglishTeacher/f5e66e67e326e9003111c3597e6ddfbe2276b283/special/2026-12-31-21.mp4"
                    response=requests.get(url,timeout=60)
                    assert response.ok and response.content==path.read_bytes()
                    if not response.headers.get('Content-Type','').startswith('video/'):
                        url=p.upload(path,today,hr)
                assert due>now()+timedelta(minutes=5)
                payload=dict(channelId=p.CHANNELS[service],text=caption,assets=[{'video':{'url':url}}],schedulingType='automatic',mode='customScheduled',dueAt=due.isoformat())
                if service=='instagram':payload['metadata']={'instagram':{'type':'reel','shouldShareToFeed':True}}
                if service=='facebook':payload['metadata']={'facebook':{'type':'reel'}}
                result=p.buffer(p.MUTATION,{'input':payload})['createPost']
                if 'post' not in result:raise RuntimeError('Buffer rejected')
                print('accepted',day,slot,service,p.check_post(result['post'],due,caption,False),flush=True)
            print('CONFIRMED',day,slot,service,due.astimezone(p.ISTANBUL),flush=True)
        except Exception as e:
            import traceback;print([(t.name,t.lineno) for t in traceback.extract_tb(e.__traceback__)]);print('REVIEW',day,slot,service,type(e).__name__,getattr(getattr(e,'resp',None),'status',''),flush=True)
            errors.append(service)
for n,slot,h,m,targets in [(31,21,21,0,list(p.CHANNELS))]:
    try:run(today.replace(day=n),slot,h,m,targets)
    except Exception as e:
        print('PRECHECK',n,slot,type(e).__name__,flush=True)
        errors.append(slot)
if errors:raise SystemExit('Check receipts before any further action')
