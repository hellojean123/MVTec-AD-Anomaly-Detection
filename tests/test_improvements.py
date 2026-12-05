import numpy as np
import torch
from sklearn.covariance import oas
from src.oas import oas_covariance
from src.extended_metrics import extended_metrics


def test_oas_matches_sklearn():
    x = np.random.default_rng(3).normal(size=(3, 20, 100))
    actual = oas_covariance(torch.tensor(x), 0).numpy()
    for i in range(3):
        np.testing.assert_allclose(actual[i], oas(x[i])[0], atol=1e-12)


def test_pro_perfect_and_tied():
    masks = np.array([[[0, 1], [0, 0]], [[1, 1], [0, 0]]], dtype=bool)
    assert extended_metrics(masks, masks.astype(float))['aupro_030'] == 1
    assert abs(extended_metrics(masks, masks*0.)['aupro_030']-.15) < 1e-12


def test_regions_equal_weight_despite_area():
    masks = np.array([[[1,0,0,0]], [[1,1,1,0]]], dtype=bool)
    maps = np.array([[[.9,.5,.5,.5]], [[.1,.1,.1,.5]]])
    assert abs(extended_metrics(masks, maps)['aupro_030']-.5) < 1e-12
