"""Install pinned upstream skill files in the project, without running downloaded code."""
import hashlib, io, os, shutil, tempfile, urllib.request, zipfile
from pathlib import Path

VERSIONS={
    'reverse-video':('0b4e1b329c38e7420aeb6d11488ab4c49ef90e7d','10708f4685f0089aeb413d010d1ecad559e0823fe04f5e0f4c3ed754ed6f6fe2'),
    'style-short':('7b091fbd96bcb42f25f0e196eccc8cb6f415882e','114273bdb639d9ee401153230118044dd2de32f6ad2c997cef07dc2af8bb7e67')
}
ROOT=Path(__file__).resolve().parents[1]/'.agents'/'skills'

def install(name,archive,root=ROOT):
    rev,checksum=VERSIONS[name]
    if hashlib.sha256(archive).hexdigest()!=checksum:
        raise ValueError(f'Unexpected {name} archive. Check its source before updating the pin.')
    root.mkdir(parents=True,exist_ok=True)
    dest=root/name
    if dest.exists():
        if (dest/'.revision').read_text().strip()!=rev:
            raise FileExistsError(dest)
        print(name,'already installed')
        return
    with tempfile.TemporaryDirectory(dir=root) as directory, zipfile.ZipFile(io.BytesIO(archive)) as z:
        prefix=f'{name}-{rev}/'
        target=Path(directory)/'skill'
        for member in z.infolist():
            if not member.filename.startswith(prefix):raise ValueError('Unexpected path')
            rel=Path(member.filename[len(prefix):])
            if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe path')
            if member.is_dir():continue
            path=target/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(member) as src,path.open('xb') as out:shutil.copyfileobj(src,out)
        if not all((target/f).is_file() for f in ('SKILL.md','LICENSE')):raise ValueError('Incomplete skill')
        (target/'.revision').write_text(rev)
        target.rename(dest)
    print(name,rev)

if __name__=='__main__':
    for name,(revision,_) in VERSIONS.items():
        with urllib.request.urlopen(f'https://codeload.github.com/kelano86/{name}/zip/{revision}',timeout=90) as response:
            install(name,response.read())
