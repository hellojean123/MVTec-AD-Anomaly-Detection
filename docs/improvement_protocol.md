# 探索性改进预先声明

在原bottle测试集已被观察后设计，因此属于探索性实验，不能声称独立确认性验证。原24组基线保持不变。

1. PaDiM-OAS：每位置使用sklearn OAS同公式的自适应协方差收缩，额外1e-6对角数值稳定项，100维不变。
2. PatchCore coreset10：仅将coreset比例由1%改为10%。
3. resolution384：两种方法输入由256改为384；热力图双线性缩回256，GT直接从原始掩码最近邻缩放至256，维持主评测协议。图片分数仍为模型原生分数。

每种变体使用10%、100%正常样本，种子0/1/2，共6+6+12=24组。全组公开，不根据测试集挑选配置。基线同子集配对比较。

新增Pixel AP和归一化AUPRO@FPR<=0.30。AUPRO采用8连通区域，每区域权重相等；全测试背景计入FPR，精确遍历所有唯一分数阈值，边界线性插值。利用正像素权重1/所在区域面积的加权ROC计算，TPR恰好等于各区域覆盖率平均值。包含正常测试图，无逐图分数归一化。各缺陷类型与全部20张正常测试图合并进行分类型评测。

理论来源：
- PatchCore论文及官方代码：https://github.com/amazon-science/patchcore-inspection
- OAS参考实现：https://scikit-learn.org/stable/modules/generated/sklearn.covariance.OAS.html
- PaDiM基础实现：https://github.com/open-edge-platform/anomalib/tree/v2.2.0

不更换backbone，不调整测试集，不用测试标注拟合模型。未来DINOv2等作为独立扩展。

分辨率实验沿用Anomalib原生平滑参数，因此其相对物体尺度的平滑范围也会改变。该变体衡量整个384输入流程，不能把收益全部归因于新增图像细节；可在后续单独控制平滑范围。
