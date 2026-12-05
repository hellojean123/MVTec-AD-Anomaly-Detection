import json
import os
import platform
from pathlib import Path
import torch
import timm

Path('results').mkdir(exist_ok=True)
m = timm.create_model('resnet18', pretrained=False, features_only=True)
info = dict(python=platform.python_version(), torch=torch.__version__, cuda=torch.version.cuda,
            gpu=torch.cuda.get_device_name(0), visible=os.environ.get('CUDA_VISIBLE_DEVICES'),
            pretrained=m.pretrained_cfg)
Path('results/environment_check.json').write_text(json.dumps(info, indent=2))
print(json.dumps(info, indent=2))
