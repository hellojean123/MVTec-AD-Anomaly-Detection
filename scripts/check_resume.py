import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
import yaml
from src.runner import make_model
from src.dataset import Bottle
cfg = yaml.safe_load(Path('configs/bottle.yaml').read_text())
test = Bottle(cfg['data_root'], 'test', cfg['image_size'])
for method in ['patchcore', 'padim']:
    root = Path('results/smoke') / f'{method}_f1_s0'
    model = make_model(method, cfg).cuda()
    model.load_state_dict(torch.load(root/'checkpoint.pt', map_location='cuda', weights_only=True))
    model.eval()
    with torch.no_grad():
        score = model(test[0][0].unsqueeze(0).cuda()).pred_score.item()
    expected = json.loads((root/'predictions.json').read_text())[0]['score']
    assert abs(score-expected) <= max(1e-5, abs(expected)*1e-5), (method, score, expected)
    print(method, 'checkpoint restore PASS')
