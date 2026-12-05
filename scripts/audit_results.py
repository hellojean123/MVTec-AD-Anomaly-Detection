"""Recompute exact AUROC and verify paired, nested experiment subsets."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.metrics import evaluate

runs = list(Path('results/runs').glob('*/metrics.json'))
assert len(runs) == 24, f'Incomplete matrix: {len(runs)}/24'
manifests = []
for seed in [0, 1, 2]:
    previous = []
    for fraction in [.1, .25, .5, 1.]:
        paired = []
        for method in ['patchcore', 'padim']:
            root = Path('results/runs') / f'{method}_f{fraction:g}_s{seed}'
            subset = json.loads((root/'subset.json').read_text())
            assert all('/train/good/' in p for p in subset)
            paired.append(subset)
            manifests.append(json.loads((root/'test_manifest.json').read_text()))
            m = json.loads((root/'metrics.json').read_text())
            assert m['n_train'] == len(subset)
            z = np.load(root/'maps.npz')
            actual = evaluate(z['labels'], z['scores'], z['masks'], z['maps'])
            for key in actual:
                assert abs(actual[key]-m[key]) < 1e-12
        assert paired[0] == paired[1]
        assert paired[0][:len(previous)] == previous
        previous = paired[0]
assert all(m == manifests[0] for m in manifests)
Path('results/audit.json').write_text(json.dumps(dict(
    complete_runs=24, exact_auroc_recomputed=True, paired_subsets=True,
    nested_subsets=True, fixed_test_manifest=True), indent=2))
print('PASS: 24 runs, exact AUROC, paired and nested subsets, fixed test set')
