"""Install pinned animation resources for the Antigravity project skills. Python 3.12 on Linux."""
import argparse, hashlib, os, shutil, subprocess, sys, tarfile, tempfile, urllib.request, zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent.parent
ROOT=BASE/'.agents'/'animation-pack'
KIT=ROOT/'kit'
REV='e225238a715e5533c0c8f1579eb159a2b849760a'
ARCHIVE='f724f3bd1919c9b0cddf85d25e5e7d601fdadea7b8ab6fa5eb01d020479307aa'
ASR='sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8'
SKILLS='anthropic breakdown dan-koe graph kurzgesagt low-poly map-route minecraft minimalistic-graphics ps2 roblox sims stick-figure vox zach-3d-films zach-d-films'.split()
MODELS={'kokoro-v1.0.onnx':'7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
        'voices-v1.0.bin':'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}

def fetch(url,out,expected):
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        path=Path(tmp)/'download'
        if out.exists():path=out
        else:
            with urllib.request.urlopen(url,timeout=300) as src,path.open('wb') as dst:
                shutil.copyfileobj(src,dst)
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
                raise ValueError('Check upstream checksum for '+out.name)
        if path!=out:path.replace(out)

def unpack():
    if ROOT.exists():
        if (ROOT/'.revision').read_text().strip()!=REV:raise ValueError('Unexpected existing kit')
        return
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
        archive=Path(tmp)/'skills.zip'
        fetch('https://codeload.github.com/artemnovitckii/claude-animation-skills/zip/'+REV,archive,ARCHIVE)
        with zipfile.ZipFile(archive) as z:z.extractall(tmp)
        folder=Path(tmp)/('claude-animation-skills-'+REV)
        for path in folder.rglob('*'):
            if path.suffix in ('.sh','.py'):path.chmod(0o755)
        (folder/'.revision').write_text(REV)
        folder.rename(ROOT)

def run(*cmd):
    subprocess.run(cmd,cwd=KIT,check=True)

def voice():
    py=KIT/'.venv/bin/python'
    if not py.exists():run(sys.executable,'-m','venv','.venv')
    run(py,'-m','pip','install','numpy','scipy','soundfile','kokoro-onnx==0.4.9','sherpa-onnx==2.0.4')
    models=KIT/'models'
    for name,checksum in MODELS.items():
        fetch('https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'+name,models/name,checksum)
    if not (models/ASR).exists():
        with tempfile.TemporaryDirectory(dir=models) as tmp:
            archive=Path(tmp)/(ASR+'.tar.bz2')
            fetch('https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'+archive.name,archive,
                  '32138e576b4f074155bb3c51f3a7c242c741948b5fce2c6e670cfbf43ccd4775')
            with tarfile.open(archive) as t:t.extractall(tmp,filter='data')
            (Path(tmp)/ASR).rename(models/ASR)

def check(with_voice):
    for name in SKILLS:
        for parent in [BASE/'.agents',ROOT]:
            path=parent/'skills'/name/'SKILL.md'
            if not path.read_text().startswith('---\nname: '+name+'\n'):raise ValueError(path)
        folder=ROOT/'skills'/name
        if name not in ('stick-figure','zach-3d-films','zach-d-films'):
            for item in ('template.html','build.py'):
                if not (folder/item).is_file():raise ValueError(folder/item)
    for tool in ('ffmpeg','ffprobe','node','npx'):
        if not shutil.which(tool):raise RuntimeError('Missing '+tool)
    for f in ['vendor/gsap.min.js','anim.py','../skills/stick-figure/engine/make.sh','../skills/zach-d-films/engine/render.mjs']:
        if not (KIT/f).is_file():raise ValueError(f)
    run('node','-e',"require('three');require('playwright').chromium.launch().then(b=>b.close())")
    if with_voice:
        run('.venv/bin/python','-c','import kokoro_onnx,sherpa_onnx,soundfile,scipy')
        for f in [*MODELS,ASR+'/tokens.txt',ASR+'/encoder.int8.onnx',ASR+'/encoder.int8.weights',ASR+'/decoder.int8.onnx',ASR+'/joiner.int8.onnx']:
            if not (KIT/'models'/f).is_file():raise ValueError(f)
    print('Verified',len(SKILLS),'workspace entries and shared kit. Voice checks:',with_voice)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    p.add_argument('--voice',action='store_true')
    args=p.parse_args()
    if not args.check:
        unpack()
        if not (KIT/'node_modules/.bin/playwright').exists():
            run('npm','ci','--ignore-scripts','--no-audit','--no-fund')
        run('node_modules/.bin/playwright','install','chromium')
        fetch('https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js',KIT/'vendor/gsap.min.js',
              '28033e449a31ebcc396e5be8b13b63152bf03094288fb5867034321927bce087')
        run('npx','--yes','hyperframes@0.8.34','--version')
        if args.voice:voice()
    check(args.voice)
