import json
from pathlib import Path

rows = [json.loads(p.read_text()) for p in sorted(Path('results/runs').glob('*/metrics.json'))]
lines = ['# MVTec AD bottle 无监督工业异常检测实验报告', '',
         f'完成状态：已完成 {len(rows)}/24 组正式实验。未完成项不填入推测结果。', '',
         '## 1. 背景与任务', '',
         '工业缺陷样本稀少，正常图像相对易得。本研究仅用正常图拟合模型，输出图片异常分数和像素热力图，比较记忆库最近邻方法与位置高斯建模方法。', '',
         '## 2. 数据集与评测', '',
         'MVTec AD bottle 含209张正常训练图和83张测试图，异常类型为大破损、细小破损和污染。数据遵循CC BY-NC-SA 4.0；下载与逐图哈希见results。所有测试像素统一展平计算Pixel AUROC，包括正常图。无测试集调参或阈值拟合。', '',
         '## 3. 方法与实现', '',
         '两种方法复用Anomalib 2.2.0，冻结ResNet18预训练特征。PatchCore用layer2/3、1% coreset及9邻居图片分数；PaDiM用layer1/2/3及100维位置高斯模型。实现及论文差异见[算法说明](methods.md)。', '',
         '## 4. 环境与参数', '',
         '服务器gpu228，独立Conda环境mvtec-ad；输入256×256，特征提取batch=8；固定3个种子。实际GPU和软件版本见每组metrics.json，完整环境见results/environment.txt。', '',
         '## 5. 基线与消融结果', '',
         '|方法|比例|种子|样本数|Image AUROC|Pixel AUROC|训练秒|推理毫秒|',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
for r in rows:
    lines.append(f"|{r['method']}|{r['fraction']}|{r['seed']}|{r['n_train']}|{r['image_auroc']:.6f}|{r['pixel_auroc']:.6f}|{r['train_seconds']:.2f}|{r['inference_ms']:.2f}|")
lines += ['', '### 基线存储开销与计算', '']
for r in rows:
    if r['fraction'] == 1 and r['seed'] == 0:
        lines.append(f"- {r['method']}：完整checkpoint {r['checkpoint_bytes']/1024**2:.2f} MiB，拟合{r['train_seconds']:.3f}秒，单图推理{r['inference_ms']:.3f}毫秒。")
        if 'memory_bank_shape' in r:
            lines.append(f"  特征库形状{r['memory_bank_shape']}，存储{r['memory_bank_bytes']/1024**2:.2f} MiB；最近邻采用精确距离计算。")
summary_path = Path('results/metrics/summary.json')
if summary_path.exists():
    summary = json.loads(summary_path.read_text())
    lines += ['', '### 三种子均值 ± 样本标准差', '',
              '|方法|比例|重复数|Image AUROC|Pixel AUROC|', '|---|---:|---:|---:|---:|']
    for s in summary:
        imstd, pxstd = s['image_auroc_std'], s['pixel_auroc_std']
        lines.append(f"|{s['method']}|{s['fraction']}|{s['n_seeds']}|{s['image_auroc_mean']:.6f} ± {imstd or 0:.6f}|{s['pixel_auroc_mean']:.6f} ± {pxstd or 0:.6f}|")
    full = {s['method']:s for s in summary if s['fraction']==1}
    if len(full)==2:
        pc,pd = full['patchcore'],full['padim']
        lines += ['', f"全样本下，PatchCore与PaDiM平均Image AUROC分别为{pc['image_auroc_mean']:.4f}和{pd['image_auroc_mean']:.4f}；平均Pixel AUROC分别为{pc['pixel_auroc_mean']:.4f}和{pd['pixel_auroc_mean']:.4f}。图像排序与像素定位指标衡量不同方面，不能相互替代。"]
lines += ['', '均值与样本标准差见[汇总](../results/metrics/summary.json)。', '',
          '## 6. 可视化与困难案例', '',
          '![消融](../results/figures/ablation.png)', '',
          '![代表案例](../results/qualitative/representative.png)', '',
          '![困难案例](../results/qualitative/hard_cases.png)', '',
          '最低分异常与最高分正常用于检查排序困难；未设置决策阈值，因此不能直接称为确定的误检或漏检。具体类型与图片编号见qualitative/selection.json及原始分数。', '',
          '## 7. 局限与改进', '',
          '仅研究单一类别；分辨率缩放可能丢失细小缺陷。小样本PaDiM协方差依赖正则化；PatchCore的1% coreset压缩可能损失正常模式。AUROC只衡量排序，不能直接说明某个生产阈值的误报率。后续可在独立正常验证集设计阈值，并扩展类别和重复次数。', '',
          '## 8. 结论', '',
          '只有真实完成的实验可支持方法比较；详细数值见上表。跨类别推广及显著性结论仍需额外实验。', '',
          '## 9. 参考文献', '',
          '- Bergmann et al., MVTec AD, CVPR 2019. https://www.mvtec.com/research-teaching/datasets/mvtec-ad',
          '- Roth et al., Towards Total Recall in Industrial Anomaly Detection. https://arxiv.org/abs/2106.08265',
          '- Defard et al., PaDiM. https://arxiv.org/abs/2011.08785',
          '- Anomalib 2.2.0. https://github.com/open-edge-platform/anomalib/tree/v2.2.0', '',
          '## 10. AI辅助编程说明', '',
          'Codex辅助环境排查、工程开发、协议检查及报告整理。模型核心来自Anomalib。结果由真实执行脚本生成，失败与未完成事项保留，不以AI生成数值替代实验。']
Path('docs').mkdir(exist_ok=True)
if Path('docs/analysis.md').exists():
    lines += ['', '## 11. 实测结果与失败案例详细讨论', '', Path('docs/analysis.md').read_text(encoding='utf-8')]
Path('docs/experiment_report.md').write_text('\n'.join(lines), encoding='utf-8')
