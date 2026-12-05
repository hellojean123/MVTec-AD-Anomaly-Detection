import numpy as np
from sklearn.metrics import roc_auc_score


def evaluate(labels, scores, masks, maps):
    assert np.isfinite(scores).all() and np.isfinite(maps).all()
    assert masks.shape == maps.shape
    return {'image_auroc': float(roc_auc_score(labels, scores)),
            'pixel_auroc': float(roc_auc_score(masks.reshape(-1), maps.reshape(-1)))}
