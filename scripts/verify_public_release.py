import json
import urllib.request
from pathlib import Path
url='https://api.github.com/repos/hellojean123/MVTec-AD-Anomaly-Detection/releases/tags/bottle-data-models-v1'
request=urllib.request.Request(url,headers={'User-Agent':'mvtec-release-verification'})
with urllib.request.urlopen(request,timeout=60) as response:
    release=json.load(response)
assert not release['draft']
manifest=json.loads(Path('results/release_manifest.json').read_text())
assets={a['name']:a for a in release['assets']}
for item in manifest['assets']:
    actual=assets[item['file']]
    assert actual['size']==item['bytes']
    assert actual.get('digest')=='sha256:'+item['sha256']
assert len(assets)==len(manifest['assets'])+2
report=dict(url=release['html_url'],public=True,assets=len(assets),checkpoints=manifest['checkpoint_count'],all_archive_sha256_verified=True)
Path('results/release_public_verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
