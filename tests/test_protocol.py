import numpy as np
from src.dataset import subset_indices
from src.metrics import evaluate


def test_nested_and_shared():
    for seed in [0, 1, 2]:
        small = subset_indices(209, .1, seed)
        large = subset_indices(209, .5, seed)
        assert small == large[:len(small)]
        assert len(set(large)) == len(large)
        assert len(subset_indices(209, 1., seed)) == 209


def test_global_pixel_auroc_and_ties():
    masks = np.array([[[0, 1]], [[0, 1]]])
    maps = np.array([[[.1, .9]], [[.2, .8]]])
    assert evaluate([0, 1], [.1, .9], masks, maps) == {'image_auroc': 1., 'pixel_auroc': 1.}
    assert evaluate([0, 1], [1, 1], masks, maps*0)['pixel_auroc'] == .5
