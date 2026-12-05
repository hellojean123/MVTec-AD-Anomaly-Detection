import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score
from src.extended_metrics import extended_metrics
from src.runner import save_json
from src.metrics import evaluate

out = Path('results/improvement_analysis')
out.mkdir(exist_ok=True)
roots = [p.parent for p in Path('results/improvements').glob('*/*/metrics.json')]
assert len(roots)==24, len(roots)
roots += [p.parent for p in Path('results/runs').glob('*/metrics.json')
          if json.loads(p.read_text())['fraction'] in [.1, 1.]]
records = []
for root in sorted(roots):
    m = json.loads((root/'metrics.json').read_text())
    variant = root.parent.name if 'improvements' in root.parts else 'baseline'
    cache = out / f"{variant}_{root.name}.json"
    if cache.exists():
        records.append(json.loads(cache.read_text()))
        continue
    z = np.load(root/'maps.npz')
    assert z['maps'].shape == (83,256,256)
    for key,value in evaluate(z['labels'],z['scores'],z['masks'],z['maps']).items():
        assert abs(value-m[key]) < 1e-12
    baseline_root = Path('results/runs')/root.name
    assert json.loads((root/'subset.json').read_text()) == json.loads((baseline_root/'subset.json').read_text())
    assert json.loads((root/'test_manifest.json').read_text()) == json.loads((baseline_root/'test_manifest.json').read_text())
    predictions = json.loads((root/'predictions.json').read_text())
    types = np.array([Path(p['path']).parent.name for p in predictions])
    m.update(variant=variant, **extended_metrics(z['masks'], z['maps']))
    m['by_type'] = {}
    for category in ['broken_large', 'broken_small', 'contamination']:
        select = (types == category) | (types == 'good')
        m['by_type'][category] = dict(
            image_auroc=float(roc_auc_score(z['labels'][select], z['scores'][select])),
            pixel_auroc=float(roc_auc_score(z['masks'][select].ravel(), z['maps'][select].ravel())),
            **extended_metrics(z['masks'][select], z['maps'][select]))
    save_json(cache, m)
    records.append(m)
    print('Analyzed', root, flush=True)
save_json(out/'all_records.json', records)
save_json(out/'audit.json', dict(new_runs=24, baseline_runs=12, common_grid=[256,256], exact_auroc_recomputed=True, paired_subsets=True, fixed_test_set=True))
summary = []
for variant, method in sorted(set((r['variant'], r['method']) for r in records)):
    for fraction in [.1, 1.]:
        group = [r for r in records if (r['variant'],r['method'],r['fraction'])==(variant,method,fraction)]
        item = dict(variant=variant, method=method, fraction=fraction, n_seeds=len(group))
        for key in ['image_auroc','pixel_auroc','pixel_ap','aupro_030','inference_ms','checkpoint_bytes']:
            values = [r[key] for r in group]
            item[key+'_mean'] = float(np.mean(values))
            item[key+'_std'] = float(np.std(values,ddof=1))
        summary.append(item)
save_json(out/'summary.json', summary)
lines = ['# 探索性改进实验报告', '', '原24组基线保留，新增24组全部公开。配置与评测见[预先声明](improvement_protocol.md)。所有像素指标在统一256×256网格计算。', '',
         '|变体|方法|比例|Image AUROC|Pixel AUROC|Pixel AP|AUPRO@0.30|推理ms|', '|---|---|---:|---:|---:|---:|---:|---:|']
for r in summary:
    values = '|'.join(f"{r[k+'_mean']:.5f} ± {r[k+'_std']:.5f}" for k in ['image_auroc','pixel_auroc','pixel_ap','aupro_030','inference_ms'])
    lines.append(f"|{r['variant']}|{r['method']}|{r['fraction']}|{values}|")
lines += ['', '## 相同种子配对差值（改进减基线）', '', '|变体|方法|比例|ΔImage AUROC|ΔPixel AUROC|ΔPixel AP|ΔAUPRO|','|---|---|---:|---:|---:|---:|---:|']
for r in summary:
    if r['variant']=='baseline':
        continue
    base = next(b for b in summary if b['variant']=='baseline' and b['method']==r['method'] and b['fraction']==r['fraction'])
    deltas = '|'.join(f"{r[k+'_mean']-base[k+'_mean']:+.5f}" for k in ['image_auroc','pixel_auroc','pixel_ap','aupro_030'])
    lines.append(f"|{r['variant']}|{r['method']}|{r['fraction']}|{deltas}|")
lines += ['', '## 全样本分类型均值', '', '|变体|方法|缺陷|Pixel AUROC|Pixel AP|AUPRO|','|---|---|---|---:|---:|---:|']
for variant, method in sorted(set((r['variant'], r['method']) for r in records)):
    group = [r for r in records if r['variant']==variant and r['method']==method and r['fraction']==1.]
    for category in ['broken_large','broken_small','contamination']:
        values = '|'.join(f"{np.mean([r['by_type'][category][k] for r in group]):.5f}" for k in ['pixel_auroc','pixel_ap','aupro_030'])
        lines.append(f'|{variant}|{method}|{category}|{values}|')
lines += ['', '## 解释与局限', '', '这些变体依据已观察的bottle测试结果设计，属于探索性研究。所有配置固定后执行，不以最优种子或单一指标选择结论。均值差异不等于统计显著。原分类型结果在results/improvement_analysis/all_records.json；各类型均与全部正常图合并评测，不把只有异常样本的Image AUROC作为有效指标。', '', 'OAS改变统计估计，10% coreset改变模型容量，384改变输入细节与计算成本，三者独立变化，不能将其收益混为一谈。', '', '![对比](../results/improvement_analysis/comparison.png)']
if Path('docs/improvement_discussion.md').exists():
    lines += ['', Path('docs/improvement_discussion.md').read_text(encoding='utf-8')]
Path('docs/improvement_report.md').write_text('\n'.join(lines), encoding='utf-8')
fig, axes=plt.subplots(1,3,figsize=(13,4))
group=[r for r in summary if r['fraction']==1.]
for ax, key in zip(axes,['pixel_auroc','pixel_ap','aupro_030']):
    ax.bar(range(len(group)),[r[key+'_mean'] for r in group],yerr=[r[key+'_std'] for r in group],capsize=3)
    ax.set_xticks(range(len(group)),[r['method']+'\n'+r['variant'] for r in group],rotation=45,ha='right',fontsize=7)
    ax.set_title(key)
fig.tight_layout()
fig.savefig(out/'comparison.png',dpi=180)
