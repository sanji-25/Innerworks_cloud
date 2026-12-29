"""Single-writer YouTube publisher. Only the explicit publish command writes to YouTube."""
from datetime import datetime, timedelta, timezone
import hashlib, json, os, re, sys, time
from pathlib import Path
from inspect_video import OUT, VIDEO, digest

IST=timezone(timedelta(hours=5, minutes=30))
UTC=timezone.utc
SCOPES=['https://www.googleapis.com/auth/'+s for s in ('youtube.upload','youtube.readonly','yt-analytics.readonly')]
TOKEN=Path.home()/'.innerworks'/'youtube.token'
PILOT='yzoUQBqYVVE'

def require(condition,message):
    if not condition: raise ValueError(message)

def authorize(path):
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow=InstalledAppFlow.from_client_secrets_file(path,SCOPES)
    cred=flow.run_local_server(port=0,access_type='offline',prompt='consent select_account')
    require(cred.refresh_token,'No refresh token')
    yt,_,_=connect(cred)
    TOKEN.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with os.fdopen(os.open(TOKEN,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w') as f:
        f.write(cred.to_json())
    print('Keep this file private:',TOKEN)

def connect(cred=None):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    if cred is None:
        raw=os.environ.get('IW_YOUTUBE_JSON') or TOKEN.read_text()
        config=json.loads(raw)
        require(config.get('token_uri')=='https://oauth2.googleapis.com/token','Unexpected token endpoint')
        cred=Credentials.from_authorized_user_info(config,SCOPES)
    api=build('youtube','v3',credentials=cred,cache_discovery=False)
    channels=api.channels().list(mine=True,part='id,snippet,contentDetails').execute()['items']
    channel=check_channel(channels,os.environ.get('IW_CHANNEL_ID',''))
    return api,channel['contentDetails']['relatedPlaylists']['uploads'],cred

def check_channel(channels,expected):
    require(re.fullmatch(r'UC[\w-]{22}',expected) and len(channels)==1 and channels[0]['id']==expected
            and channels[0]['snippet']['title'].strip().lower()=='innerworks','Wrong or unspecified InnerWorks channel')
    return channels[0]

def recent(api,playlist):
    page=None
    for _ in range(4):
        batch=api.playlistItems().list(playlistId=playlist,part='contentDetails',maxResults=50,pageToken=page).execute()
        ids=[v['contentDetails']['videoId'] for v in batch.get('items',[])]
        if ids:
            yield from api.videos().list(id=','.join(ids),part='snippet,status,statistics,contentDetails').execute()['items']
        page=batch.get('nextPageToken')
        if not page: break

def parse(value):
    return datetime.fromisoformat(value.replace('Z','+00:00'))

def slot(now,items):
    local=now.astimezone(IST)
    occupied=set()
    for v in items:
        s=v['status']
        stamp=s.get('publishAt') or (v['snippet']['publishedAt'] if s['privacyStatus']=='public' else None)
        if stamp: occupied.add(parse(stamp).astimezone(IST).date())
    for delta in range(8):
        day=local.date()+timedelta(days=delta)
        if day.weekday() not in (0,2,4): continue
        when=datetime(day.year,day.month,day.day,19,tzinfo=IST)
        if delta==0 and when<=local+timedelta(hours=2): continue
        if day not in occupied: return when
        if delta>0: break
    return None

def fingerprint(ep):
    lines=' '.join(s.lower() for _,s in ep['shots'])
    return hashlib.sha256(re.sub(r'\W','',lines).encode()).hexdigest()[:20]

def check_episode(ep,items):
    require(ep['audience']=='general' and re.fullmatch('[a-z0-9-]{4,70}',ep['id']),'Invalid audience or ID')
    require(ep['id']!='borrowed-seconds-1' and ep['series'].lower() not in ('zero seal','borrowed seconds'),
            'Demo and pilot are never uploaded')
    require(fingerprint(ep)!=fingerprint(json.loads(Path('example.json').read_text())),'Sample text')
    require(len(ep['description'].encode())<4000 and not re.search(r'[<>]',ep['title']+ep['description']),'Invalid copy')
    for v in items:
        sn=v['snippet']
        require(sn['title'].strip().casefold()!=ep['title'].strip().casefold()
                and 'iw-'+ep['id'] not in sn.get('tags',[]) and 'script-'+fingerprint(ep) not in sn.get('tags',[]),
                'Duplicate upload or unresolved draft')

def approved():
    review=json.loads((OUT/'review.json').read_text())
    receipt=json.loads((OUT/'verified.json').read_text())
    require(receipt=={'video':digest(VIDEO),'script':digest(OUT/'timings.json')},'Render changed')
    require(review.get('video')==receipt['video'] and review.get('script')==receipt['script'],'Review is stale')
    direction=json.loads((OUT/'direction.json').read_text())
    prior=digest(OUT/'previous.mp4')
    require(direction['video']==receipt['video'] and direction.get('prior_video')==prior
            and prior!=receipt['video'] and review.get('prior_video')==prior,'Compare both renders again')
    require(json.loads((OUT/'previous.json').read_text())['id']==json.loads((OUT/'timings.json').read_text())['id'],
            'Compare revisions of the same episode')
    for key in ('listened','original','hook','story','continuity','motion','sound','captions','loop','general_audience'):
        require(review.get(key) is True,'Review failed: '+key)
    require(len(review.get('revision',''))>35 and review.get('source','').startswith('https://'),'Review requires evidence')
    return json.loads((OUT/'timings.json').read_text()),review

def publish(api,playlist):
    require(os.environ.get('IW_LIVE')=='YES','Live publishing disabled')
    ep,review=approved()
    items=list(recent(api,playlist))
    check_episode(ep,items)
    target=slot(datetime.now(UTC),items)
    require(target and target.isoformat()==review.get('slot'),'No matching open slot. Recheck plan.')
    stamp=target.astimezone(UTC).isoformat().replace('+00:00','Z')
    marker=OUT/('upload-'+ep['id']+'.json')
    body={'snippet':{'title':ep['title'],'categoryId':'1','defaultLanguage':'en',
          'description':ep['description']+'\n\nOriginal InnerWorks animation. Synthetic narration with Kokoro. #Shorts',
          'tags':['iw-'+ep['id'],'script-'+fingerprint(ep),ep['series'],'Part '+str(ep['part'])]},
          'status':{'privacyStatus':'private','publishAt':stamp,'selfDeclaredMadeForKids':False}}
    upload(api,body,marker,target,VIDEO)

def upload(api,body,marker,target,video):
    require(os.environ.get('IW_LIVE')=='YES','Live publishing disabled')
    stamp=body['status']['publishAt']
    from googleapiclient.http import MediaFileUpload
    media=MediaFileUpload(str(video),mimetype='video/mp4',resumable=True,chunksize=4194304)
    request=api.videos().insert(part='snippet,status',body=body,media_body=media)
    with marker.open('x') as f:json.dump({'slot':stamp,'state':'uncertain'},f)
    response=None
    while response is None:
        _,response=request.next_chunk(num_retries=0)
    vid=response['id']
    marker.write_text(json.dumps({'id':vid,'slot':stamp,'state':'checking'}))
    print('Uploaded ID',vid,flush=True)
    for _ in range(20):
        results=api.videos().list(part='status,snippet',id=vid).execute()['items']
        if results:
            item=results[0]
            status=item['status']
            require(item['snippet']['channelId']==os.environ['IW_CHANNEL_ID'],'Channel mismatch')
            require(status['uploadStatus'] not in ['failed','rejected','deleted'],'Upload failed')
            if status['uploadStatus']=='processed':
                require(status['privacyStatus']=='private' and status.get('publishAt') and parse(status['publishAt'])==target,
                        'Check Studio: schedule not confirmed')
                marker.write_text(json.dumps({'id':vid,'slot':stamp,'state':'scheduled'}))
                print('Schedule confirmed',target.isoformat(),'https://youtube.com/shorts/'+vid)
                return
        time.sleep(15)
    raise RuntimeError('Check Studio before retrying. No confirmed schedule.')

def plan(api,playlist,cred):
    items=list(recent(api,playlist))
    when=slot(datetime.now(UTC),items)
    print('Next eligible slot:',when.isoformat() if when else 'ALREADY COVERED')
    for v in items[:12]:
        print(v['id'],v['snippet']['title'],v['status'].get('publishAt',v['status']['privacyStatus']),
              v['snippet']['publishedAt'],v['statistics'].get('viewCount'))
    from googleapiclient.discovery import build
    analytics=build('youtubeAnalytics','v2',credentials=cred,cache_discovery=False)
    today=datetime.now(UTC).date()
    for v in [v for v in items if v['status']['privacyStatus']=='public'][:6]:
        day=parse(v['snippet']['publishedAt']).astimezone(IST).date()
        if (today-day).days<3:continue
        result=analytics.reports().query(ids='channel==MINE',startDate=str(day),endDate=str(day+timedelta(days=1)),
            filters='video=='+v['id'],metrics='engagedViews,averageViewPercentage,shares,subscribersGained').execute()
        print('First two reporting dates',v['id'],result.get('rows','pending'))

if __name__=='__main__':
    action=sys.argv[1]
    if action=='auth':authorize(sys.argv[2])
    else:
        api,playlist,cred=connect()
        if action=='plan':plan(api,playlist,cred)
        elif action=='publish':publish(api,playlist)
