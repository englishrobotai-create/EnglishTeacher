import youtube_lessons as y, publish_lessons as p
import time,hashlib,os
from datetime import datetime,date,timedelta
from pathlib import Path
assert os.environ['GITHUB_RUN_ATTEMPT']=='1'
day=date(2026,12,31)
due=p.due_at(day,21)
assert datetime.now(p.ISTANBUL).date()==day and datetime.now(p.ISTANBUL)+timedelta(minutes=15)<due
cred,expected=y.channel_credentials()
api=y.build('youtube','v3',credentials=cred,cache_discovery=False)
ch=y.channel_info(api,expected)
assert ch['id']=='UCn59OQGyIixTod-kPc1OEkA'
file=Path('special/new-year-2027-20.mp4')
sha='sha256-'+hashlib.sha256(file.read_bytes()).hexdigest()
assert sha=='sha256-906da8533bf43fc1118c8df5bb7438a7c3402f5861cc2d7ea9d3133e53247856'
old=api.videos().list(part='snippet,status',id='4SIR8FbwkPM').execute()['items'][0]
assert old['snippet']['channelId']==expected and p.parse_due(old['status']['publishAt'])==due and 'london-new-year-31s' in old['snippet']['tags']
ids=[i['contentDetails']['videoId'] for i in api.playlistItems().list(part='contentDetails',playlistId=ch['contentDetails']['relatedPlaylists']['uploads'],maxResults=50).execute()['items']]
for v in api.videos().list(part='snippet,status',id=','.join(ids)).execute()['items']:
    assert sha not in v['snippet'].get('tags',[])
body={'snippet':{k:old['snippet'][k] for k in ('title','description','categoryId')},'status':{'privacyStatus':'private','selfDeclaredMadeForKids':False,'containsSyntheticMedia':True}}
body['snippet'].update(title='Happy New Year! ✨ Mutlu yıllar 2027 #Shorts',description="Happy New Year! ✨ Mutlu yıllar!\n\nBirlikte öğreneceğimiz nice yıllara! 2027 size sağlık ve gülümsemek için sayısız neden getirsin. 💛\n\nYapay zekâ ile hazırlanmıştır.\n#HappyNewYear #2027 #İngilizceÖğren",tags=['new-year-20s',sha])
vid=api.videos().insert(part='snippet,status',body=body,notifySubscribers=False,media_body=y.MediaFileUpload(str(file),mimetype='video/mp4',resumable=True)).execute(num_retries=0)['id']
print('PRIVATE',vid,flush=True)
for _ in range(30):
 time.sleep(4)
 items=api.videos().list(part='snippet,status,contentDetails',id=vid).execute()['items']
 if items and items[0]['status']['uploadStatus']=='processed':
    item=items[0]
    assert item['status']['privacyStatus']=='private' and not item['status'].get('publishAt') and sha in item['snippet']['tags']
    print('READY',vid,item['contentDetails']['duration'])
    break
else:raise ValueError('Check Studio')
