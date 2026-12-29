"""Evaluate two local renders on the same scale. No external media retrieval."""
import json, subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from inspect_video import OUT, VIDEO, digest

def stats(x):
    x=np.asarray(x,dtype=float)
    if x.size==0 or not np.all(np.isfinite(x)):raise ValueError('Unreadable sound')
    def db(v):return round(float(20*np.log10(max(v,1e-8))),2)
    return {'peak_dbfs':db(np.abs(x).max()),'rms_dbfs':db(np.sqrt(np.mean(x*x))),
            'clipped_fraction':round(float(np.mean(abs(x)>=.9999)),7)}

def decode(path):
    data=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-t','30','-vn','-ar','22050','-ac','1','-f','f32le','-'])
    return np.frombuffer(data,dtype='<f4')

def sample(path):
    data=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-t','30','-an','-vf','fps=4,scale=144:256:force_original_aspect_ratio=decrease,pad=144:256:(ow-iw)/2:(oh-ih)/2','-pix_fmt','rgb24','-f','rawvideo','-'])
    frames=np.frombuffer(data,dtype=np.uint8).reshape(-1,256,144,3)
    if len(frames)<2:raise ValueError('Need at least half a second of reference video')
    movement=np.abs(np.diff(frames.astype(np.int16),axis=0)).mean(axis=(1,2,3))
    return frames,{'sample_fps':4,'mean_frame_change':round(float(movement.mean()),2),
                   'large_change_seconds':[round((i+1)/4,2) for i,x in enumerate(movement) if x>32],
                   'mean_rgb':frames.mean(axis=(0,1,2)).round().astype(int).tolist()}

def main(previous=None):
    tim=json.loads((OUT/'timings.json').read_text())
    raw,voice,final=[decode(p) for p in (OUT/'original.wav',OUT/'voice.wav',VIDEO)]
    tracks={'original':stats(raw),'timed_voice':stats(voice),'encoded':stats(final)}
    if tracks['encoded']['peak_dbfs']>-.15 or tracks['encoded']['rms_dbfs']< -35:
        raise ValueError('Check audio headroom and loudness before continuing')
    # Same RMS for listening only. Never use this montage as release audio.
    excerpts=[]
    for clip in (raw,voice,final):
        part=clip[:7*22050].astype(float)
        gain=min(.90/max(.0001,np.max(abs(part))),.12/max(.0001,np.sqrt(np.mean(part**2))))
        excerpts.extend([part*gain,np.zeros(11025)])
    with wave.open(str(OUT/'listen.wav'),'wb') as f:
        f.setparams((1,2,22050,0,'NONE','NONE'))
        f.writeframes((np.concatenate(excerpts)*32767).astype('<i2').tobytes())
    current,motion=sample(VIDEO)
    report={'video':digest(VIDEO),'voice_tempo':tim['voice_tempo'],'audio':tracks,'current':motion,
            'narration_wpm':round(sum(len(line.split()) for line in tim['lines'])*60/27),
            'shot_boundaries_seconds':np.cumsum(tim['durations']).round(3).tolist()}
    if previous:
        path=Path(previous).resolve(strict=True)
        if not path.is_file() or digest(path)==report['video']:raise ValueError('Select a different local render')
        other,report['prior']=sample(path)
        report['prior_video']=digest(path)
        length=min(len(other),len(current))
        picks=np.linspace(0,length-1,12).astype(int)
        sheet=Image.new('RGB',(6*304,2*291),'#0a1326')
        draw=ImageDraw.Draw(sheet)
        font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',14)
        for n,i in enumerate(picks):
            x,y=n%6*304,n//6*291
            draw.text((x+6,y+6),f'{i/4:.2f}s    PRIOR          CURRENT',fill='white',font=font)
            for dx,arr in [(0,other),(146,current)]:
                sheet.paste(Image.fromarray(arr[i]),(x+dx,y+30))
        sheet.save(OUT/'comparison.jpg',quality=94)
    (OUT/'direction.json').write_text(json.dumps(report,indent=2))
    print('Check out/listen.wav, out/looks.jpg and out/direction.json',tracks)
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else None)
