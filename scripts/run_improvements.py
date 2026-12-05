import copy
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from src.runner import run, save_json

base = yaml.safe_load(Path('configs/bottle.yaml').read_text())
matrix = [('oas', ['padim']), ('coreset10', ['patchcore']), ('resolution384', ['patchcore', 'padim'])]
for variant, methods in matrix:
    cfg = copy.deepcopy(base)
    cfg['results_root'] = f'results/improvements/{variant}'
    cfg['eval_size'] = 256
    if variant == 'oas':
        cfg['padim'].update(covariance='oas', oas_epsilon=1e-6)
    if variant == 'coreset10':
        cfg['patchcore']['coreset_ratio'] = .1
    if variant == 'resolution384':
        cfg['image_size'] = 384
    save_json(f'configs/improvements/{variant}.json', cfg)
    for fraction in [.1, 1.]:
        for seed in base['seeds']:
            for method in methods:
                run(cfg, method, fraction, seed)
