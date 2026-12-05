"""Aggregate all seeds and preserve hard examples without tuning on test labels."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

root = Path('results')
rows = [json.loads(p.read_text()) for p in sorted((root/'runs').glob('*/metrics.json'))]
if not rows:
    raise SystemExit('No completed experiments')
(root/'metrics').mkdir(exist_ok=True)
(root/'figures').mkdir(exist_ok=True)
(root/'qualitative').mkdir(exist_ok=True)
fields = ['method', 'fraction', 'seed', 'n_train', 'train_seconds', 'image_auroc',
          'pixel_auroc', 'inference_ms', 'checkpoint_bytes']
with (root/'metrics/all_runs.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
summary = []
for method in ['patchcore', 'padim']:
    for frac in [.1, .25, .5, 1.]:
        group = [r for r in rows if r['method'] == method and r['fraction'] == frac]
        if not group:
            continue
        item = dict(method=method, fraction=frac, n_seeds=len(group))
        for metric in ['image_auroc', 'pixel_auroc', 'inference_ms', 'train_seconds']:
            item[metric+'_mean'] = float(np.mean([r[metric] for r in group]))
            item[metric+'_std'] = float(np.std([r[metric] for r in group], ddof=1)) if len(group)>1 else None
        summary.append(item)
(root/'metrics/summary.json').write_text(json.dumps(summary, indent=2))
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for ax, metric in zip(axes, ['image_auroc', 'pixel_auroc']):
    for method in ['patchcore', 'padim']:
        g = [r for r in summary if r['method'] == method]
        ax.errorbar([r['fraction']*100 for r in g], [r[metric+'_mean'] for r in g],
                    yerr=[r[metric+'_std'] or 0 for r in g], marker='o', capsize=4, label=method)
    ax.set(xlabel='Normal training data (%)', ylabel=metric, ylim=(0, 1.02))
    ax.legend()
fig.tight_layout()
fig.savefig(root/'figures/ablation.png', dpi=180)
plt.close(fig)

base = root/'runs'
pc = base/'patchcore_f1_s0'
pd = base/'padim_f1_s0'
if (pc/'maps.npz').exists() and (pd/'maps.npz').exists():
    a, b = np.load(pc/'maps.npz'), np.load(pd/'maps.npz')
    predictions = json.loads((pc/'predictions.json').read_text())
    paths = [r['path'] for r in predictions]
    indices = []
    for category in ['good', 'broken_large', 'broken_small', 'contamination']:
        indices.append(next(i for i,p in enumerate(paths) if Path(p).parent.name==category))
    # Hardest positive and highest-scoring normal for each method: ranking failures,
    # no test-derived decision threshold and no claim of calibrated FN/FP rates.
    hard = []
    diagnostics = {}
    for method, data in [('patchcore', a), ('padim', b)]:
        positives = np.flatnonzero(data['labels']==1)
        normals = np.flatnonzero(data['labels']==0)
        hard.extend([int(positives[np.argmin(data['scores'][positives])]),
                     int(normals[np.argmax(data['scores'][normals])])])
        outside = [int(i) for i in positives if not data['masks'][i].reshape(-1)[np.argmax(data['maps'][i])]]
        if outside:
            hard.append(min(outside, key=lambda i: data['scores'][i]))
        inversions = [(int(i), int(j)) for i in positives for j in normals if data['scores'][i] <= data['scores'][j]]
        diagnostics[method] = dict(peak_outside_gt=[paths[i] for i in outside],
                                  ranking_inversions=[dict(anomaly=paths[i], normal=paths[j]) for i,j in inversions])
    (root/'qualitative/diagnostics.json').write_text(json.dumps(diagnostics, indent=2))
    (root/'qualitative/selection.json').write_text(json.dumps({'representative': indices, 'hard': hard}, indent=2))
    for name, selected in [('representative', indices), ('hard_cases', sorted(set(hard)))]:
        fig, axes = plt.subplots(len(selected), 6, figsize=(16, 3*len(selected)), squeeze=False)
        for row, i in enumerate(selected):
            image = np.asarray(Image.open(paths[i]).convert('RGB').resize((256,256)))
            for j, content in enumerate([image,a['masks'][i],a['maps'][i],b['maps'][i],image,image]):
                axes[row,j].imshow(content, cmap='jet' if j in [2,3] else 'gray')
                if j in [4,5]:
                    axes[row,j].imshow((a if j==4 else b)['maps'][i], cmap='jet', alpha=.45)
                axes[row,j].axis('off')
            axes[row,0].set_title(Path(paths[i]).parent.name+'/'+Path(paths[i]).name)
        for ax,title in zip(axes[0,1:],['GT','PatchCore','PaDiM','PC overlay','PD overlay']):
            ax.set_title(title)
        fig.tight_layout()
        fig.savefig(root/f'qualitative/{name}.png', dpi=150)
        plt.close(fig)
print(f'Aggregated {len(rows)}/24 experiments')
