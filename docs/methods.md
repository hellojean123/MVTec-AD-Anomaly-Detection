# 算法原理与代码讲解

两种方法均冻结 ResNet18，提取 ImageNet 预训练特征，无反向传播或梯度训练。使用 Anomalib 2.2.0 原生 Torch 模块，不使用 Lightning 自动划分验证集，避免测试数据参与拟合或自动归一化。

## PatchCore

提取 layer2、layer3，局部 3×3 平均池化，将低分辨率特征插值到 layer2 空间尺度，拼接成 patch 向量。正常训练图的向量构成初始记忆库，Anomalib KCenterGreedy 通过随机投影和贪心覆盖选择 1% coreset。测试 patch 到记忆库的最近邻欧氏距离形成异常图，经插值与平滑还原到输入尺度；图片分数使用原生 9 邻居重加权。

配置的 1% coreset 是预先确定的资源折中，并非根据测试指标选择。使用 ResNet18 与原论文常见 WideResNet50 配置存在差别，指标不可直接当作论文复现数值。

## PaDiM

拼接 layer1、layer2、layer3 特征，随机选择 100 个通道。同一空间位置在不同正常图间形成样本，估计均值和完整协方差；Anomalib 加对角正则以稳定求逆。测试向量到该位置高斯分布的马氏距离作为异常度，经插值和平滑生成热力图，最大像素异常度作为图片分数。10% 子集只有20张图，少于100维，正则化尤为重要。

src/runner.py 的 make_model 创建原生模型，run 完成特征提取、拟合、checkpoint、评测和原子写入。src/dataset.py 中 subset_indices 保证两种算法使用相同的嵌套样本。src/metrics.py 使用 sklearn 精确 AUROC。

权重由 Anomalib TimmFeatureExtractor 的 timm ResNet18 默认 ImageNet 配置加载；实际 timm 版本记录于每次 metrics.json。必须保存下载日志和权重来源信息，不能以随机初始化替代下载失败的预训练权重。

参考：
- PatchCore: https://arxiv.org/abs/2106.08265
- PaDiM: https://arxiv.org/abs/2011.08785
- Anomalib 实现：https://github.com/open-edge-platform/anomalib/tree/v2.2.0/src/anomalib/models/image
- 数据集：https://www.mvtec.com/research-teaching/datasets/mvtec-ad
