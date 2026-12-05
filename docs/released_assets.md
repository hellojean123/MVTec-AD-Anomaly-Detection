# 数据与全部模型下载

按项目所有者最新要求，数据和模型发布到本仓库的GitHub Releases，代码历史继续排除大型二进制。

发布页：https://github.com/hellojean123/MVTec-AD-Anomaly-Detection/releases/tag/bottle-data-models-v1

内容：原始bottle类别归档；原24组实验、改进24组实验以及2组smoke的全部50个checkpoint。模型按实验变体、方法和种子分包；每包保留原results目录结构、配置、样本清单、指标、分数和预训练来源。另附manifest.json及DATA_LICENSE_AND_SOURCES.txt。完整热力图数组不包含在本次模型发布中，可从模型重新推理。

## 下载与还原

在项目根目录，安装GitHub CLI后执行：

```bash
gh release download bottle-data-models-v1 --repo hellojean123/MVTec-AD-Anomaly-Detection --dir release_assets
python scripts/verify_release_assets.py
mkdir -p data/mvtec_ad
tar -xJf release_assets/mvtec-ad-bottle-original.tar.xz -C data/mvtec_ad
for archive in release_assets/*.tar.gz; do tar -xzf "$archive"; done
python scripts/validate_data.py
```

模型为PyTorch state_dict，必须用对应run/config.json创建模型后加载；PaDiM-OAS必须使用本仓库src/oas.py。它们不是独立TorchScript模型。恢复到原路径后，可使用统一run入口重新推理；因为maps.npz未发布，入口会加载已有checkpoint生成maps并核验配置。

## 许可证和使用范围

MVTec AD bottle归档未经修改。数据作者为Paul Bergmann、Michael Fauser、David Sattlegger、Carsten Steger，来源为[MVTec AD](https://www.mvtec.com/research-teaching/datasets/mvtec-ad)，遵循[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)；保留署名、非商业和相同方式共享要求。数据许可证不被项目代码许可证替代。

checkpoint包含timm ResNet18 ImageNet预训练骨干和正常数据拟合的统计量，来源及预训练配置在每包pretrained.json中。用户需保留适用的上游许可和数据使用限制。

所有上传资产均先核对本地manifest中的SHA256，再核对GitHub返回的服务端digest与字节数；验证记录见results/release_upload.json。
