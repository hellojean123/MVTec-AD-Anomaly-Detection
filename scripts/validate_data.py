import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dataset import validate
result = validate('data/mvtec_ad/bottle')
Path('results').mkdir(exist_ok=True)
Path('results/data_manifest.json').write_text(json.dumps(result, indent=2))
print(result['counts'])
