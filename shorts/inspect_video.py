"""Check the actual encoded streams and make an inspection sheet from the output."""
import hashlib, json, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image
OUT=Path('out')
VIDEO=OUT/'episode.mp4'
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda:src.read(1048576),b''):h.update(chunk)
    return h.hexdigest()
def verify():
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_streams',str(VIDEO)]))
    video,audio=meta['streams']
    if (video['codec_name'],video['nb_frames'],video['r_frame_rate'])!=('h264','900','30/1') or (video['width'],video['height']) not in ((720,1280),(1080,1920)):
        raise ValueError(f"Wrong video format: {video['codec_name']} {video['width']}x{video['height']} {video['nb_frames']}f {video['r_frame_rate']}")
    if audio['codec_name']!='aac' or any(abs(float(x['duration'])-30)>.02 for x in (video,audio)):
        raise ValueError(f"Bad audio or duration: {audio['codec_name']} v={video['duration']} a={audio['duration']}")
    check=subprocess.run(['ffmpeg','-hide_banner','-i',str(VIDEO),'-vf','blackdetect=d=0.12,freezedetect=n=-60dB:d=0.6','-af','volumedetect','-f','null','-'],capture_output=True,text=True,check=True)
    (OUT/'scan.log').write_text(check.stderr)
    if any(s in check.stderr for s in ['black_start:','freeze_start:','mean_volume: -inf']):
        raise ValueError('Black frames, frozen video or silent audio. See out/scan.log')
    with wave.open('out/mix.wav') as f:
        sr=f.getframerate(); nch=f.getnchannels()
        pcm=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)
        if nch>1: pcm=pcm.reshape(-1,nch).mean(axis=1)
    tim=json.loads((OUT/'timings.json').read_text())
    cuts=np.rint(np.cumsum([0]+tim['durations'])*30).astype(int)
    spf=sr/30.0
    targets=[round(i*7.5) for i in range(12)]
    for start,end in zip(cuts,cuts[1:]):
        if start<cuts[-2] and np.mean(pcm[int(start*spf):int(end*spf)]**2)**.5<300:
            raise ValueError('Quiet narration')
        targets.extend([int(start+(end-start)*q) for q in (.1,.36,.61,.86)])
    targets.extend([880,890,895,899])
    board=Image.new('RGB',(6*200,8*352))
    proc=subprocess.Popen(['ffmpeg','-v','error','-i',str(VIDEO),'-vf','scale=198:350','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
    for i in range(900):
        data=proc.stdout.read(198*350*3)
        if len(data)!=198*350*3:raise ValueError('Short decode')
        if i in targets:
            frame=Image.frombytes('RGB',(198,350),data)
            for j in (k for k,v in enumerate(targets) if v==i):
                board.paste(frame,(j%6*200,j//6*352))
    if proc.wait():raise ValueError('Decode error')
    board.save(OUT/'review.jpg',quality=94)
    if digest(OUT/'frames/00000.jpg')!=digest(OUT/'frames/00899.jpg'):
        # Allow tiny JPEG parity tolerance only? No — keep exact byte match requirement strict!
        raise ValueError('Loop mismatch')
    report={'video':digest(VIDEO),'script':digest(OUT/'timings.json')}
    (OUT/'verified.json').write_text(json.dumps(report,indent=2))
    print(report)
if __name__=='__main__':verify()

