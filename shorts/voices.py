"""Local CPU synthesis. Voice identity and cadence stay fixed across episodes."""
import hashlib, os, shutil, subprocess, urllib.request, wave
from pathlib import Path
import numpy as np

CAST={'narrator':('af_heart',.94),'mira':('af_bella',.93),
      'clockmaker':('bm_george',.93),'shadow':('am_onyx',.87),
      'guard':('am_fenrir',1.0)}
ASSETS={'kokoro-v1.0.onnx':'7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
        'voices-v1.0.bin':'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}

def engine(cache):
    import onnxruntime as rt
    from kokoro_onnx import Kokoro
    for name,expected in ASSETS.items():
        dest=cache/name
        path=dest if dest.exists() else dest.with_suffix('.part')
        if path!=dest:
            url='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'+name
            with urllib.request.urlopen(url,timeout=240) as src, path.open('wb') as out:
                shutil.copyfileobj(src,out)
        with path.open('rb') as file:
            digest=hashlib.sha256()
            for data in iter(lambda:file.read(1048576),b''):digest.update(data)
        if digest.hexdigest()!=expected:
            raise ValueError('Invalid download. Remove '+str(path)+' before retrying.')
        if path!=dest:path.replace(dest)
    opts=rt.SessionOptions()
    opts.intra_op_num_threads=3
    session=rt.InferenceSession(str(cache/'kokoro-v1.0.onnx'),opts,providers=['CPUExecutionProvider'])
    return Kokoro.from_session(session,str(cache/'voices-v1.0.bin'))

def takes(cache,lines,roles):
    if len(lines)!=len(roles) or any(role not in CAST for role in roles):
        raise ValueError('Provide one supported speaker per line')
    folder=cache/'cast'
    folder.mkdir(exist_ok=True)
    model=None
    for line,role in zip(lines,roles):
        name,rate=CAST[role]
        key=hashlib.sha256(repr((ASSETS,name,rate,line)).encode()).hexdigest()
        path=folder/(key+'.wav')
        if not path.exists():
            if model is None:model=engine(cache)
            samples,sr=model.create(line,voice=name,speed=rate,lang='en-gb' if name.startswith('b') else 'en-us')
            tmp=path.with_suffix('.tmp.wav')
            subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ar',str(sr),'-ac','1','-i','-','-ar','22050',str(tmp)],
                           input=np.asarray(samples,dtype='<f4').tobytes(),check=True)
            tmp.replace(path)
        with wave.open(str(path),'rb') as f:
            yield np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
