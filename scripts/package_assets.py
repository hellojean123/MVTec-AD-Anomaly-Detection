"""Package all fitted checkpoints, preserving run metadata; no caches or secrets."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

dest = Path('release_assets')
dest.mkdir(exist_ok=True)
groups = {}
for base in [Path('results/runs'), Path('results/smoke'), *Path('results/improvements').glob('*')]:
    if not base.is_dir():
        continue
    for checkpoint in sorted(base.glob('*/checkpoint.pt')):
        run = checkpoint.parent
        metrics = json.loads((run/'metrics.json').read_text())
        name = ('baseline' if base.name=='runs' else base.name) + '-' + metrics['method'] + '-seed' + str(metrics['seed'])
        groups.setdefault(name, []).append(run)
manifest = {'data_license':'CC-BY-NC-SA-4.0', 'assets':[], 'checkpoint_count':0}
for name, runs in sorted(groups.items()):
    archive = dest/(name+'.tar.gz')
    if not archive.exists():
        with tarfile.open(archive.with_suffix('.tmp'), 'w:gz', compresslevel=1) as tar:
            for run in runs:
                for file in sorted(run.iterdir()):
                    if file.name=='checkpoint.pt' or file.suffix=='.json':
                        tar.add(file, arcname=file.as_posix())
        archive.with_suffix('.tmp').replace(archive)
    assert archive.stat().st_size < 2*1024**3
    count = len(runs)
    manifest['checkpoint_count'] += count
    manifest['assets'].append(dict(file=archive.name, bytes=archive.stat().st_size,
        sha256=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest(), checkpoints=count))
    print(name, archive.stat().st_size, flush=True)
data = dest/'mvtec-ad-bottle-original.tar.xz'
if not data.exists():
    shutil.copyfile('data/bottle.tar.xz',data)
manifest['assets'].append(dict(file=data.name,bytes=data.stat().st_size,
    sha256=hashlib.file_digest(data.open('rb'),'sha256').hexdigest(), checkpoints=0))
assert manifest['checkpoint_count']==50, manifest['checkpoint_count']
(dest/'manifest.json').write_text(json.dumps(manifest,indent=2))
(dest/'DATA_LICENSE_AND_SOURCES.txt').write_text('MVTec AD bottle dataset, original unmodified category archive.\nAuthors: Paul Bergmann, Michael Fauser, David Sattlegger, Carsten Steger.\nSource: https://www.mvtec.com/research-teaching/datasets/mvtec-ad\nMirror: https://hf-mirror.com/datasets/XavierZXY/MvT-tar/resolve/main/bottle.tar.xz\nLicense: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International\nhttps://creativecommons.org/licenses/by-nc-sa/4.0/\nNo commercial use. Redistribution must retain attribution and license.\nDataset paper: MVTec AD, CVPR 2019.\nModel checkpoints include frozen timm resnet18.a1_in1k features and fitted normal-data statistics.\nPretrained source metadata is included in each run pretrained.json.\nThe dataset license is not replaced by any code license.\n')
print('Packaged',manifest['checkpoint_count'],'checkpoints',flush=True)
