import os
os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')
import timm
timm.create_model('resnet18', pretrained=True, features_only=True)
print('ImageNet weights cached successfully', flush=True)
