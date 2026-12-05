# MVTec AD bottle 工业异常检测

**课程交付包：** [下载代码、可视化、PPT讲解说明与提交说明](https://github.com/hellojean123/MVTec-AD-Anomaly-Detection/releases/tag/course-handoff-20261205)。包含9页交接文档、12页PPT提纲与讲解要点、1页提交说明及模型下载步骤。

**数据与全部50个模型已提供GitHub Release下载：** [发布页](https://github.com/hellojean123/MVTec-AD-Anomaly-Detection/releases/tag/bottle-data-models-v1)。还原方式、SHA256校验和许可证见[资产说明](docs/released_assets.md)。

基于 Anomalib 2.2.0 的 PatchCore 与 PaDiM，统一 ResNet18 ImageNet 预训练特征、256×256 输入。只使用 train/good；测试集不用于训练、阈值选择或参数调节。

## 复现

Linux / CUDA 环境，推荐 Python 3.12。先安装与驱动兼容的 PyTorch，再安装 requirements.txt。

```bash
conda create -n mvtec-ad python=3.12
conda activate mvtec-ad
pip install -r requirements.txt
python scripts/download_data.py
python -m pytest -q
CUDA_VISIBLE_DEVICES=4 python -m src.runner --smoke
CUDA_VISIBLE_DEVICES=4 python scripts/run_baseline.py
CUDA_VISIBLE_DEVICES=4 python scripts/run_ablation.py
python scripts/plot_results.py
python scripts/audit_results.py
python scripts/build_report.py
```

指定服务器目录 `/ptpool/home/houjianan/mvtec_ad_anomaly_detection`。持久化运行：

```bash
tmux new-session -d -s mvtec_experiments 'bash scripts/pipeline.sh > logs/pipeline.log 2>&1'
tail -f logs/baseline.log logs/ablation.log
```

所有参数在 configs/bottle.yaml。同一种子下对 209 张训练图产生固定排列，使用前 20/52/104/209 张。24 组包含基线的 seed=0、100% 两组，避免重复计算。smoke 使用独立目录，不计入正式指标。

## 结果与恢复

results/runs 下每次运行保存配置、训练清单、测试清单、模型、原始分数、热力图、软件版本和状态。完成标记为 metrics.json；相同配置且checkpoint和maps均存在时再次启动会跳过；全新克隆将重新拟合并生成这些未入库产物。训练完成后中断可从 checkpoint.pt 恢复评测；训练阶段中断重新拟合当前一组，已完成组保留。配置发生变更会拒绝复用旧结果。

Pixel AUROC 将所有测试图像（包括正常图）的 256×256 像素统一展平后精确计算，不是逐图 AUROC 平均，不做每图归一化。掩码用最近邻缩放。单图延迟使用 batch=1、3 次预热及 CUDA 同步，包含特征提取与异常评分，排除读盘及预处理。

完整 checkpoint 包含 backbone；单独记录 PatchCore 特征库大小。原始数据、checkpoint 和完整 maps.npz 不入 Git，保留于服务器。摘要与 PNG 可入库。

报告由真实完成的 metrics.json 生成；未完成运行不补值。研究协议与方法细节见 docs/。

## 探索性改进

在同一环境、项目根目录执行：

```bash
CUDA_VISIBLE_DEVICES=4 HF_ENDPOINT=https://hf-mirror.com python scripts/run_improvements.py
python scripts/analyze_improvements.py
```

新增24组独立结果位于results/improvements，原基线不变。384输入的热力图统一回256网格评测。新增Pixel AP、8连通区域等权AUPRO@0.30，以及三类缺陷分别与正常测试图的评测。新方法细节和探索性限制见docs/improvement_protocol.md，结果见docs/improvement_report.md。分析脚本需要服务器上的原始maps.npz；新克隆须先复现基线与改进实验。
