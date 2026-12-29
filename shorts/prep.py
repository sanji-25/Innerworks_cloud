"""Prepare a new episode without an online speech service."""
import hashlib, json, os, shutil, subprocess, sys, urllib.request, wave
from pathlib import Path
import numpy as np
from voices import takes
root = Path(__file__).resolve().parent
os.chdir(root)
cache = Path('.cache')
cache.mkdir(exist_ok=True)
out = Path('out')
out.mkdir(exist_ok=True)
names = ['town','mark','attack','catch','return','mentor','shadow']
def prepare(ep):
    if ep.get('renderer') == 'lantern_debt':
        if not (len(ep.get('shots', [])) == 7 and all(s.strip() for _, s in ep['shots'])
                and len(ep.get('ending', '')) <= 20 and len(ep.get('title', '')) <= 95
                and ep.get('part') in range(1, 6) and ep.get('audience') == 'general'):
            raise ValueError('Check modular episode fields against queue/lantern-debt-1.json')
        subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','raster.cpp','-o','.cache/raster.so'],check=True)
        from audio_fx import synthesize_episode_audio
        ep['out_w'], ep['out_h'] = 1080, 1920
        synthesize_episode_audio(ep, cache, out)
        return
    shots = ep['shots']
    if not (len(shots)==7 and all(k in names and s.strip() for k,s in shots)
            and len(ep['ending'])<=16 and len(ep['badge'])<=10
            and 0<=ep['number']<=99 and ep['palette'] in ('sunset','ice','jade')
            and len(ep['title'])<=95 and ep['part'] in range(1,6)):
        raise ValueError('Check episode fields against example.json')
    if len({k for k,s in shots})<4:
        raise ValueError('Vary the shots')
    lines=[s for k,s in shots]
    subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','raster.cpp','-o','.cache/raster.so'],check=True)
    sr=22050
    audio=[]
    ep.setdefault('speakers',['narrator']*len(lines))
    for raw in takes(cache,lines,ep['speakers']):
        active=np.flatnonzero(np.abs(raw.astype(float))>260)
        if not len(active): raise ValueError('Silent voice clip')
        audio.append(raw[max(0,active[0]-900):active[-1]+2000])
    speech=27
    speed=sum(map(len,audio))/(sr*speech)
    if not .80<=speed<=1.28:
        raise ValueError(f'Narration speed {speed:.2f} outside range. Adjust word count toward {round(len(" ".join(lines).split())/speed)}.')
    lengths=np.array(list(map(len,audio)))
    sizes=np.rint(lengths/lengths.sum()*sr*speech).astype(int)
    sizes[-1]+=sr*speech-sum(sizes)
    mix=np.zeros(sr*30)
    dry=np.zeros_like(mix)
    starts=[]
    cur=0
    for (kind,_),raw,n in zip(shots,audio,sizes):
        starts.append(cur/sr)
        data=subprocess.check_output(['ffmpeg','-loglevel','error','-f','s16le','-ar',str(sr),'-i','-','-af',f'atempo={speed}','-f','s16le','-'],input=raw.tobytes())
        y=np.frombuffer(data,dtype='<i2')[:n].astype(float)/32768
        y[-220:]*=np.linspace(1,0,220)
        dry[cur:cur+len(y)]=y
        cue={'attack':.43 if ep['badge'].upper()=='SECONDS' else .23,'catch':.4,'return':.54,'shadow':.6}.get(kind)
        if cue:
            at=cur+int(cue*n)
            t=np.arange(sr//2)/sr
            mix[at:at+len(t)]+=.18*np.sin(2*np.pi*(145*t-94*t*t))*np.exp(-9*t)
            if kind in ('attack','return'):
                rng=np.random.default_rng(44)
                noise=rng.normal(size=len(t))
                sweep=np.convolve(noise,np.ones(14)/14,mode='same')
                mix[at-len(t):at]+=.21*sweep*np.sin(np.pi*t*2)**2
                mix[at:at+len(t)]+=.09*noise*np.exp(-35*t)
        cur+=int(n)+3780
    if ep['badge'].upper()=='SECONDS':
        for tick in range(29):
            at=tick*sr
            t=np.arange(1400)/sr
            mix[at:at+len(t)]+=.074*np.sin(2*np.pi*(995+tick%2*431)*t)*np.exp(-95*t)
    original=np.concatenate([np.r_[clip,np.zeros(3780)] for clip in audio])/32768
    # Linear shared gain keeps vocal dynamics intact and reserves headroom for AAC.
    total=dry+mix
    gain=min(1.12,.88/max(abs(total).max(),abs(dry).max(),1e-6))
    for name,signal in [('original',original),('voice',dry*gain),('mix',total*gain)]:
        with wave.open(str(out/(name+'.wav')),'wb') as f:
            f.setparams((1,2,sr,0,'NONE','NONE'))
            f.writeframes((signal*32767).astype('<i2').tobytes())
    ep['voice_tempo']=speed
    # Envelope for speech-driven jaw motion. Effects never move the mouth.
    rms=np.sqrt(np.mean(dry.reshape(900,735)**2,axis=1))
    ep['jaw']=np.minimum(1,np.convolve(rms,[.2,.6,.2],mode='same')*12).round(3).tolist()
    ep.update(lines=lines+[''],scene=[names.index(k) for k,s in shots]+[7],
              durations=np.diff(starts+[cur/sr,30]).tolist())
    (out/'timings.json').write_text(json.dumps(ep,indent=2))
    print('Voice tempo',speed,'Scene lengths',ep['durations'])
if __name__=='__main__':
    prepare(json.loads(Path(sys.argv[1]).read_text()))
