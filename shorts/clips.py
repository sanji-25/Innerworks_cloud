"""Find CC BY leads, cut a local source, and schedule a reviewed commentary Short."""
import json, os, re, subprocess, sys, textwrap
from datetime import datetime
from pathlib import Path
import numpy as np
import publisher as yt
from voices import takes
from inspect_video import digest

ROOT=Path('clips-private')
SOURCE=ROOT/'source.mp4'
DRAFT=ROOT/'commentary.mp4'
SPEC=ROOT/'story.json'
CHECKS=('license_checked','source_matches','all_visual_rights','original_analysis',
        'listened','captions','framing','general_audience')
def read(path):
    return json.loads(path.read_text())

def find(api,query,channel=None):
    params=dict(part='snippet',type='video',videoLicense='creativeCommon',q=query,maxResults=12,order='relevance')
    if channel: params['channelId']=channel
    for item in api.search().list(**params).execute().get('items',[]):
        print(json.dumps(dict(video_id=item['id']['videoId'],creator=item['snippet']['channelTitle'],
                              title=item['snippet']['title']),ensure_ascii=False))

def credit(api,vid):
    yt.require(re.fullmatch(r'[A-Za-z0-9_-]{11}',vid),'Expected a YouTube video ID')
    videos=api.videos().list(id=vid,part='snippet,status').execute()['items']
    yt.require(len(videos)==1 and videos[0]['status'].get('license')=='creativeCommon'
               and videos[0]['status']['privacyStatus']=='public','Public CC BY source required')
    info=videos[0]['snippet']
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
    attribution=credit(api,story['video_id']) if api else 'OFFLINE DEMO ONLY'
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

def schedule(api,playlist):
    yt.require(os.getenv('IW_LIVE')=='YES' and os.getenv('IW_CLIPS_LIVE')=='YES','Clips disabled')
    story=read(SPEC)
    review=read(ROOT/'review.json')
    yt.require(review['files']==receipt() and all(review.get(k) is True for k in CHECKS),'Incomplete or stale review')
    vid=story['video_id']
    source=credit(api,vid)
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
    body=dict(snippet=dict(title=title,description=source+'\nSynthetic commentary with Kokoro. #Shorts',tags=[tag],categoryId='27'),
              status=dict(privacyStatus='private',publishAt=target.astimezone(yt.UTC).isoformat().replace('+00:00','Z'),selfDeclaredMadeForKids=False))
    yt.upload(api,body,ROOT/(tag+'.json'),target,DRAFT)

if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    action=sys.argv[1]
    if action=='demo':make()
    elif action in ('find','make','schedule'):
        api,playlist,_=yt.connect()
        if action=='find':find(api,*sys.argv[2:])
        elif action=='make':make(api)
        else:schedule(api,playlist)
    else:raise SystemExit('Use find "topic" [channel_id], make, demo or schedule')
