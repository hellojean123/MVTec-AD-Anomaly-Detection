from pathlib import Path
import hashlib
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms


def subset_indices(n, fraction, seed):
    return np.random.default_rng(seed).permutation(n)[:max(2, int(n * fraction))].tolist()


class Bottle(Dataset):
    def __init__(self, root, split, size):
        self.root, self.size = Path(root), size
        self.paths = sorted((self.root / split).glob('*/*.png'))
        if split == 'train':
            assert all(p.parent.name == 'good' for p in self.paths)
        if not self.paths:
            raise ValueError(f'No images: {root}/{split}')
        self.transform = transforms.Compose([
            transforms.Resize((size, size)), transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        p = self.paths[i]
        label = int(p.parent.name != 'good')
        mask = np.zeros((self.size, self.size), dtype=np.uint8)
        if label:
            mp = self.root / 'ground_truth' / p.parent.name / (p.stem + '_mask.png')
            mask = np.asarray(Image.open(mp).convert('L').resize(
                (self.size, self.size), Image.Resampling.NEAREST)) > 0
        return self.transform(Image.open(p).convert('RGB')), torch.from_numpy(mask.copy()), label, str(p)


def validate(root):
    root = Path(root)
    expected = {'train/good': 209, 'test/good': 20, 'test/broken_large': 20,
                'test/broken_small': 22, 'test/contamination': 21}
    counts, manifest = {}, {}
    for folder, count in expected.items():
        paths = sorted((root / folder).glob('*.png'))
        counts[folder] = len(paths)
        assert len(paths) == count, (folder, len(paths), count)
        for p in paths:
            with Image.open(p) as im:
                im.verify()
            manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
            if folder.startswith('test/') and p.parent.name != 'good':
                m = root / 'ground_truth' / p.parent.name / (p.stem + '_mask.png')
                with Image.open(m) as mask, Image.open(p) as image:
                    assert mask.size == image.size
                manifest[str(m.relative_to(root))] = hashlib.sha256(m.read_bytes()).hexdigest()
    assert len(list((root / 'ground_truth').glob('*/*.png'))) == 63
    return {'counts': counts, 'sha256': manifest}
