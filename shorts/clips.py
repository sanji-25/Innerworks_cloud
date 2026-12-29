"""Find CC BY leads, cut a local source, and schedule a reviewed commentary Short."""
import json, os, re, subprocess, sys, textwrap
from datetime import datetime
from pathlib import Path
import numpy as np
import publisher as yt
from voices import takes
from inspect_video import digest

TAMIL=('@fundamendals-og','@Kaathadiclub')
CREATORS=TAMIL+('@MrBeast','@IShowSpeed')
ROOT=Path('clips-private')
SOURCE=ROOT/'source.mp4'
DRAFT=ROOT/'commentary.mp4'
SPEC=ROOT/'story.json'
CHECKS=('no_known_dispute','license_checked','source_matches','all_visual_rights','original_analysis',
        'listened','captions','framing','general_audience')
def read(path):
    return json.loads(path.read_text())

def discoverable(item):
    status=item['status']
    channel=item['snippet']['channelId']
    blocked=ROOT/'blocked.txt'
    exclusions=set(blocked.read_text().split()) if blocked.exists() else set()
    return (status.get('privacyStatus')=='public'
            and channel!=os.getenv('IW_CHANNEL_ID') and channel not in exclusions
            and item['id'] not in exclusions and item['snippet'].get('liveBroadcastContent','none')=='none')

def eligible(item):
    return discoverable(item) and item['status'].get('license')=='creativeCommon'

def find(api,query,channel=None,*,research=False):
    params=dict(part='snippet',type='video',videoLicense='creativeCommon',q=query,maxResults=50,order='viewCount')
    if research:params.pop('videoLicense')
    if not query:params.pop('q')
    if channel: params['channelId']=channel
    hits=api.search().list(**params).execute().get('items',[])
    ids=[item['id']['videoId'] for item in hits]
    if not ids:return []
    results=api.videos().list(id=','.join(ids),part='snippet,status,statistics').execute()['items']
    leads=[]
    for item in results:
        if channel and item['snippet']['channelId']!=channel:continue
        if not discoverable(item):continue
        licensed=item['status'].get('license')=='creativeCommon'
        if not research and not licensed:continue
        info=item['snippet']
        leads.append(dict(video_id=item['id'],channel_id=info['channelId'],creator=info['channelTitle'],
                          url='https://youtu.be/'+item['id'],
                          reuse='CC BY - verify rights' if licensed else 'Research only - permission needed',
                          title=info['title'],views=int(item['statistics'].get('viewCount',0))))
    leads.sort(key=lambda x:x['views'],reverse=True)
    for lead in leads[:12]:print(json.dumps(lead,ensure_ascii=False))
    return leads[:12]

def preferred(api,*,research=False,handles=CREATORS):
    for handle in handles:
        channels=api.channels().list(part='id,snippet',forHandle=handle).execute().get('items',[])
        if len(channels)!=1 or channels[0]['snippet'].get('customUrl','').lower()!=handle.lower():
            print(handle,'unverified channel, skipped')
            continue
        channel=channels[0]['id']
        if not find(api,'',channel,research=research):
            print(handle,'no eligible matches')

def credit(api,vid,creator=None):
    yt.require(re.fullmatch(r'[A-Za-z0-9_-]{11}',vid),'Expected a YouTube video ID')
    videos=api.videos().list(id=vid,part='snippet,status').execute()['items']
    yt.require(len(videos)==1 and eligible(videos[0]),'Need an unblocked public CC BY video from another channel')
    info=videos[0]['snippet']
    if creator is not None:
        yt.require(creator in CREATORS,'Unknown preferred creator')
        channels=api.channels().list(part='id,snippet',forHandle=creator).execute().get('items',[])
        yt.require(len(channels)==1 and channels[0]['id']==info['channelId'] and
                   channels[0]['snippet'].get('customUrl','').lower()==creator.lower(),'Wrong original uploader')
    return (f"Source: {info['title']} by {info['channelTitle']}\nhttps://youtu.be/{vid}\n"
            "Creative Commons Attribution (CC BY). Edited to vertical, excerpted, original audio removed. "
            "New commentary and captions by InnerWorks.")

def choose(path):
    # Stream a tiny grayscale preview, retaining only per-second motion scores.
    cmd=['ffmpeg','-v','error','-nostdin','-i',str(path),'-an','-vf','fps=2,scale=64:36,format=gray','-f','rawvideo','-']
    scores=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        while True:
            data=proc.stdout.read(64*36*2)
            if len(data)<64*36*2:break
            a,b=np.frombuffer(data,np.uint8).astype(float).reshape(2,-1)
            scores.append(min(35,np.abs(a-b).mean()))
        yt.require(proc.wait()==0 and len(scores)>=30,'Need at least 30 seconds of readable footage')
    return int(np.argmax(np.convolve(scores,np.ones(30),'valid')))

def receipt():
    return {p.name:digest(p) for p in (SOURCE,SPEC,DRAFT,ROOT/'credits.txt')}

def make(api=None):
    story=read(SPEC)
    attribution=credit(api,story['video_id'],story.get('creator')) if api else 'OFFLINE DEMO ONLY'
    yt.require(story.get('local_reuse_verified') is True,'Verify local source rights first')
    lines=story['commentary']
    yt.require(len(lines)==7 and all(isinstance(x,str) and 0<len(x)<=110 for x in lines),'Seven commentary lines required')
    start=story.get('start')
    if start is None:start=choose(SOURCE)
    yt.require(isinstance(start,int) and start>=0,'Invalid start')
    Path(".cache").mkdir(exist_ok=True)
    audio=[]
    for samples in takes(Path('.cache'),lines,['narrator']*7):
        active=np.flatnonzero(np.abs(samples.astype(float))>260)
        yt.require(len(active)>0,'Silent commentary')
        audio.append(np.r_[samples[max(0,active[0]-900):active[-1]+1800],np.zeros(4400,dtype='<i2')])
    raw=np.concatenate(audio).astype('<i2')
    tempo=len(raw)/(29.8*22050)
    yt.require(.83<=tempo<=1.18,f'Adjust commentary length toward 30 seconds. Current {len(raw)/22050:.1f}s')
    edges=np.rint(np.cumsum([0]+list(map(len,audio)))/len(raw)*29800).astype(int)
    def stamp(ms):return f'00:00:{ms//1000:02d},{ms%1000:03d}'
    subs=ROOT/'voice.srt'
    subs.write_text(''.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{textwrap.fill(re.sub(r"[{}<>]","",line),29)}\n\n'
        for i,(a,b,line) in enumerate(zip(edges,edges[1:],lines))))
    vf=("setpts=PTS-STARTPTS,fps=30,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,"
        f"subtitles={subs}:force_style='Fontname=DejaVu Sans,Fontsize=10,Bold=1,MarginV=55,Outline=1'")
    tmp=ROOT/'candidate.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(start),'-i',str(SOURCE),'-f','s16le','-ar','22050','-i','-',
        '-map','0:v:0','-map','1:a:0','-map_metadata','-1','-vf',vf,'-af',f'atempo={tempo},apad','-t','30',
        '-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(tmp)],input=raw.tobytes(),check=True)
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(tmp)]))['streams']
    yt.require(len(streams)==2 and streams[0]['nb_frames']=='900' and all(abs(float(s['duration'])-30)<.02 for s in streams),'Incomplete clip')
    tmp.replace(DRAFT)
    (ROOT/'credits.txt').write_text(attribution)
    (ROOT/'review.json').write_text(json.dumps(dict(files=receipt(),start=start,slot='',**dict.fromkeys(CHECKS,False)),indent=2))
    print('Review',DRAFT,'start',start,attribution)

def commentary_slot(target):
    local=target.astimezone(yt.IST)
    return local.weekday()==4 and local>=datetime(2027,1,8,19,tzinfo=yt.IST)

def schedule(api,playlist):
    yt.require(os.getenv('IW_LIVE')=='YES' and os.getenv('IW_CLIPS_LIVE')=='YES','Clips disabled')
    story=read(SPEC)
    review=read(ROOT/'review.json')
    yt.require(review['files']==receipt() and all(review.get(k) is True for k in CHECKS),'Incomplete or stale review')
    vid=story['video_id']
    source=credit(api,vid,story.get("creator"))
    yt.require(source==(ROOT/'credits.txt').read_text(),'Recheck attribution')
    title=story['title']
    yt.require(0<len(title)<=95 and not re.search('[<>]',title+source),'Check title and attribution')
    items=list(yt.recent(api,playlist))
    tag='iw-clip-'+vid
    for item in items:
        sn=item['snippet']
        yt.require(tag not in sn.get('tags',[]) and sn['title'].casefold()!=title.casefold(),'Duplicate clip')
    target=yt.slot(datetime.now(yt.UTC),items)
    yt.require(target and target.isoformat()==review['slot'],'Slot unavailable')
    yt.require(commentary_slot(target),'Reserved for original animation')
    body=dict(snippet=dict(title=title,description=source+'\nSynthetic commentary with Kokoro. #Shorts',tags=[tag],categoryId='27'),
              status=dict(privacyStatus='private',publishAt=target.astimezone(yt.UTC).isoformat().replace('+00:00','Z'),selfDeclaredMadeForKids=False))
    yt.upload(api,body,ROOT/(tag+'.json'),target,DRAFT)

if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    action=sys.argv[1]
    if action=='demo':make()
    elif action in ('popular','find','tamil','preferred','make','schedule'):
        api,playlist,_=yt.connect()
        if action=='find':find(api,*sys.argv[2:])
        elif action=='popular':
            if len(sys.argv)==2:preferred(api,research=True)
            else:find(api,*sys.argv[2:],research=True)
        elif action=='tamil':preferred(api,handles=TAMIL)
        elif action=='preferred':preferred(api)
        elif action=='make':make(api)
        else:schedule(api,playlist)
    else:raise SystemExit('Use popular [topic], preferred, tamil, find "topic" [channel_id], make, demo or schedule')
