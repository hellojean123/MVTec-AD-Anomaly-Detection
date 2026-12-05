import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import random
import time
import traceback
import numpy as np
import torch
from torch.utils.data import DataLoader, Subset
import yaml
from src.dataset import Bottle, subset_indices, validate
from src.metrics import evaluate


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


def make_model(method, cfg):
    if method == 'patchcore':
        from anomalib.models.image.patchcore.torch_model import PatchcoreModel
        return PatchcoreModel(backbone=cfg['backbone'], layers=cfg[method]['layers'],
                              num_neighbors=cfg[method]['num_neighbors'])
    from anomalib.models.image.padim.torch_model import PadimModel
    model = PadimModel(backbone=cfg['backbone'], layers=cfg[method]['layers'],
                      n_features=cfg[method]['n_features'])
    if cfg[method].get('covariance') == 'oas':
        from src.oas import OASGaussian
        model.gaussian = OASGaussian(cfg[method]['oas_epsilon'])
    return model


def sync(device):
    if device.type == 'cuda':
        torch.cuda.synchronize(device)


def run(cfg, method, fraction, seed, smoke=False):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    device = torch.device(cfg['device'])
    root = Path('results/smoke' if smoke else cfg.get('results_root', 'results/runs')) / f'{method}_f{fraction:g}_s{seed}'
    root.mkdir(parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()
    if (root / 'metrics.json').exists():
        previous = json.loads((root / 'metrics.json').read_text())
        if previous['config_hash'] != fingerprint:
            raise RuntimeError('Config changed; use a new results directory')
        if (root / 'checkpoint.pt').exists() and (root / 'maps.npz').exists():
            print('SKIP', root, flush=True)
            return
    save_json(root / 'status.json', {'status': 'running'})
    try:
        train = Bottle(cfg['data_root'], 'train', cfg['image_size'])
        test = Bottle(cfg['data_root'], 'test', cfg['image_size'])
        idx = subset_indices(len(train), fraction, seed)
        if smoke:
            idx = idx[:4]
        save_json(root / 'config.json', cfg)
        save_json(root / 'subset.json', [str(train.paths[i]) for i in idx])
        save_json(root / 'test_manifest.json', [str(p) for p in test.paths])
        model = make_model(method, cfg).to(device)
        save_json(root / 'pretrained.json', model.feature_extractor.feature_extractor.pretrained_cfg)
        checkpoint = root / 'checkpoint.pt'
        sync(device)
        start = time.perf_counter()
        if checkpoint.exists():
            model.load_state_dict(torch.load(checkpoint, map_location=device, weights_only=True))
            train_seconds = json.loads((root / 'training.json').read_text())['train_seconds']
        else:
            model.train()
            model.feature_extractor.eval()
            with torch.no_grad():
                for images, *_ in DataLoader(Subset(train, idx), batch_size=cfg['batch_size'],
                                             num_workers=cfg['workers']):
                    model(images.to(device))
                if method == 'patchcore':
                    model.subsample_embedding(cfg[method]['coreset_ratio'])
                else:
                    model.fit()
            sync(device)
            train_seconds = time.perf_counter() - start
            torch.save(model.state_dict(), checkpoint.with_suffix('.tmp'))
            checkpoint.with_suffix('.tmp').replace(checkpoint)
            save_json(root / 'training.json', {'train_seconds': train_seconds})
        model.eval()
        evaluation_data = Bottle(cfg['data_root'], 'test', cfg.get('eval_size', cfg['image_size']))
        scores, maps, masks, labels, times = [], [], [], [], []
        # Single image latency includes backbone and anomaly scoring, excludes disk IO.
        with torch.no_grad():
            warm = test[0][0].unsqueeze(0).to(device)
            for _ in range(3):
                model(warm)
            for image, mask, label, _ in DataLoader(test, batch_size=1, num_workers=cfg['workers']):
                image = image.to(device)
                sync(device)
                start = time.perf_counter()
                out = model(image)
                sync(device)
                times.append(time.perf_counter() - start)
                scores.append(float(out.pred_score.item()))
                eval_size = cfg.get('eval_size', cfg['image_size'])
                amap = torch.nn.functional.interpolate(out.anomaly_map, size=(eval_size, eval_size), mode='bilinear', align_corners=False)
                maps.append(amap.squeeze().cpu().numpy())
                # Load the original mask directly at the common evaluation size.
                masks.append(evaluation_data[len(masks)][1].numpy())
                labels.append(int(label.item()))
        maps, masks = np.stack(maps), np.stack(masks)
        metrics = evaluate(np.array(labels), np.array(scores), masks, maps)
        versions = {p: importlib.metadata.version(p) for p in
                    ['torch', 'torchvision', 'anomalib', 'timm', 'scikit-learn']}
        metrics.update(method=method, fraction=fraction, seed=seed, n_train=len(idx),
                       train_seconds=train_seconds, inference_ms=float(np.mean(times)*1000),
                       checkpoint_bytes=checkpoint.stat().st_size, config_hash=fingerprint,
                       gpu=torch.cuda.get_device_name(device) if device.type == 'cuda' else 'CPU',
                       visible_devices=os.environ.get('CUDA_VISIBLE_DEVICES'), versions=versions)
        if method == 'patchcore':
            metrics['memory_bank_shape'] = list(model.memory_bank.shape)
            metrics['memory_bank_bytes'] = model.memory_bank.numel()*model.memory_bank.element_size()
        np.savez_compressed(root / 'maps.npz', maps=maps, masks=masks, scores=scores, labels=labels)
        save_json(root / 'predictions.json', [dict(path=str(p), label=y, score=s)
                  for p, y, s in zip(test.paths, labels, scores)])
        save_json(root / 'metrics.json', metrics)
        save_json(root / 'status.json', {'status': 'complete'})
        print(json.dumps(metrics), flush=True)
    except Exception:
        save_json(root / 'status.json', {'status': 'failed', 'traceback': traceback.format_exc()})
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config', default='configs/bottle.yaml')
    p.add_argument('--baseline', action='store_true')
    p.add_argument('--smoke', action='store_true')
    args = p.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    save_json('results/data_manifest.json', validate(cfg['data_root']))
    fractions = [1.0] if args.baseline or args.smoke else cfg['fractions']
    seeds = [cfg['seeds'][0]] if args.baseline or args.smoke else cfg['seeds']
    for fraction in fractions:
        for seed in seeds:
            for method in ['patchcore', 'padim']:
                run(cfg, method, fraction, seed, args.smoke)


if __name__ == '__main__':
    main()
