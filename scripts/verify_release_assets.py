import hashlib
import json
from pathlib import Path
root=Path('release_assets')
manifest=json.loads((root/'manifest.json').read_text())
for item in manifest['assets']:
    p=root/item['file']
    assert p.parent==root
    assert p.stat().st_size==item['bytes'], p.name
    assert hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==item['sha256'], p.name
    print('PASS',p.name)
print('Verified dataset and',manifest['checkpoint_count'],'checkpoints')
