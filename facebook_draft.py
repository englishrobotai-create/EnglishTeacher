"""Manual Facebook draft test. No public publishing or Buffer changes."""
import json, os, sys, time
from datetime import date
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode

GRAPH = 'https://graph.facebook.com/v27.0/'
def call(url, payload=None, raw=False):
    token = os.environ['DAILY_ENGLISH_FB_PAGE_TOKEN']
    headers = {'Authorization': 'Bearer ' + token}
    if raw:
        headers = {'Authorization':'OAuth '+token, 'offset':'0',
                   'file_size':str(len(payload)), 'Content-Type':'application/octet-stream'}
    elif payload is not None:
        payload = urlencode(payload).encode()
    try:
        with urlopen(Request(url, data=payload, headers=headers), timeout=90) as response:
            return json.load(response)
    except HTTPError as error:
        raise SystemExit(f'Meta HTTP {error.code}. Inspect draft status before any retry.') from None

def draft(video, caption):
    page = os.environ['DAILY_ENGLISH_FB_PAGE_ID']
    if not page.isdecimal() or not os.environ['DAILY_ENGLISH_FB_PAGE_TOKEN']:
        raise SystemExit('Missing Page configuration')
    me = call(GRAPH+'me?fields=id,name')
    if (me.get('id'), me.get('name')) != (page, 'Daily English'):
        raise SystemExit('Wrong page')
    endpoint = GRAPH + page + '/video_reels'
    body = video.read_bytes()
    if not body or not caption.strip():
        raise SystemExit('Missing media or caption')
    session = call(endpoint, {'upload_phase':'start'})
    vid = str(session['video_id'])
    if not vid.isdecimal():
        raise SystemExit('Invalid media ID')
    print('Facebook draft ID', vid, flush=True)
    upload = 'https://rupload.facebook.com/video-upload/v27.0/'+vid
    if session.get('upload_url') != upload:
        raise SystemExit('Unrecognized upload target')
    if call(upload, body, raw=True).get('success') is not True:
        raise SystemExit('Upload not confirmed')
    if call(endpoint, {'upload_phase':'finish','video_id':vid,'video_state':'DRAFT',
                       'description':caption}).get('success') is not True:
        raise SystemExit('Draft not confirmed')
    for _ in range(18):
        state = call(GRAPH+vid+'?fields=status,published')
        if state.get('published') is not False:
            raise SystemExit('Cannot verify draft visibility')
        if state.get('status',{}).get('video_status') == 'ready':
            print('Unpublished draft ready', vid)
            return
        time.sleep(5)
    raise SystemExit('Processing incomplete. Check existing draft before retry.')

if __name__ == '__main__':
    from pathlib import Path
    day = date.fromisoformat(sys.argv[1])
    video = Path('quiz-lessons') / f'{day}-20.mp4'
    lesson = json.loads(video.with_suffix('.json').read_text(encoding='utf8'))
    draft(video, lesson['captions']['facebook'])
