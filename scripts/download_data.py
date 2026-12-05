"""Download only bottle; archive and provenance stay local."""
import hashlib
import json
from pathlib import Path
import tarfile
import urllib.request

URL = 'https://hf-mirror.com/datasets/XavierZXY/MvT-tar/resolve/main/bottle.tar.xz'

if __name__ == '__main__':
    root = Path('data')
    root.mkdir(exist_ok=True)
    archive = root / 'bottle.tar.xz'
    if not archive.exists():
        urllib.request.urlretrieve(URL, archive)
    dest = (root / 'mvtec_ad').resolve()
    dest.mkdir(exist_ok=True)
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            target = (dest / member.name).resolve()
            if not target.is_relative_to(dest) or member.issym() or member.islnk():
                raise ValueError('Unsafe archive entry')
        tar.extractall(dest, filter='data')
    Path('results').mkdir(exist_ok=True)
    Path('results/data_source.json').write_text(json.dumps({
        'url': URL, 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'license': 'CC-BY-NC-SA-4.0',
        'official': 'https://www.mvtec.com/research-teaching/datasets/mvtec-ad'
    }, indent=2))
