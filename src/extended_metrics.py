import numpy as np
from scipy.ndimage import label
from sklearn.metrics import average_precision_score, roc_curve, auc


def extended_metrics(masks, maps, limit=.3):
    """Exact global thresholds; equally weighted 8-connected defect regions."""
    weights = np.ones(masks.shape, dtype=np.float64)
    regions = 0
    for i, mask in enumerate(masks):
        components, count = label(mask, structure=np.ones((3, 3)))
        regions += count
        areas = np.bincount(components.ravel())
        positive = components > 0
        weights[i][positive] = 1. / areas[components[positive]]
    if not regions:
        raise ValueError('No defect regions')
    fpr, pro, _ = roc_curve(masks.ravel(), maps.ravel(), sample_weight=weights.ravel(), drop_intermediate=False)
    keep = fpr <= limit
    x, y = fpr[keep], pro[keep]
    if x[-1] < limit:
        x, y = np.append(x, limit), np.append(y, np.interp(limit, fpr, pro))
    return dict(pixel_ap=float(average_precision_score(masks.ravel(), maps.ravel())),
                aupro_030=float(auc(x, y)/limit), defect_regions=regions)
