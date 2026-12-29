"""Prepare a new episode without an online speech service."""
import hashlib, json, os, shutil, subprocess, sys, urllib.request, wave
from pathlib import Path
import numpy as np
from piper import PiperVoice
root = Path(__file__).resolve().parent
os.chdir(root)
cache = Path('.cache')
cache.mkdir(exist_ok=True)
out = Path('out')
out.mkdir(exist_ok=True)
names = ['town','mark','attack','catch','return','mentor','shadow']
def prepare(ep):
    shots = ep['shots']
    if not (len(shots)==7 and all(k in names and s.strip() for k,s in shots)
            and len(ep['ending'])<=16 and len(ep['badge'])<=10
            and 0<=ep['number']<=99 and ep['palette'] in ('sunset','ice','jade')
            and len(ep['title'])<=95 and ep['part'] in range(1,6)):
        raise ValueError('Check episode fields against example.json')
    if len({k for k,s in shots})<4:
        raise ValueError('Vary the shots')
    lines=[s for k,s in shots]
    for ext,digest in [('', '6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22'),
                       ('.json','141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860')]:
        dest=cache/('lj.onnx'+ext)
        if not dest.exists():
            url='https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx'+ext
            with urllib.request.urlopen(url,timeout=120) as src, dest.open('wb') as f:
                shutil.copyfileobj(src,f)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
            dest.unlink()
            raise ValueError('Unexpected voice download. Check upstream before retrying.')
    subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','raster.cpp','-o','.cache/raster.so'],check=True)
    voice=PiperVoice.load(cache/'lj.onnx')
    sr=22050
    audio=[]
    key=hashlib.sha256(json.dumps(lines).encode()).hexdigest()
    takes=cache/'takes'/key
    takes.mkdir(parents=True,exist_ok=True)
    for index,line in enumerate(lines):
        path=takes/f'{index}.wav'
        if not path.exists():
            tmp=path.with_suffix('.tmp')
            with wave.open(str(tmp),'wb') as f:
                voice.synthesize_wav(line,f)
            tmp.replace(path)
        with wave.open(str(path),'rb') as f:
            raw=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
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
        cue={'attack':.23,'catch':.4,'return':.54,'shadow':.6}.get(kind)
        if cue:
            at=cur+int(cue*n)
            t=np.arange(sr//2)/sr
            mix[at:at+len(t)]+=.18*np.sin(2*np.pi*(145*t-94*t*t))*np.exp(-9*t)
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
    ep.update(lines=lines+[''],scene=[names.index(k) for k,s in shots]+[7],
              durations=np.diff(starts+[cur/sr,30]).tolist())
    (out/'timings.json').write_text(json.dumps(ep,indent=2))
    print('Voice tempo',speed,'Scene lengths',ep['durations'])
if __name__=='__main__':
    prepare(json.loads(Path(sys.argv[1]).read_text()))
