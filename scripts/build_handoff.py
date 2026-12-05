"""Create the teaching handoff and a compact submission bundle from vetted files."""
from pathlib import Path
import json, csv, shutil, subprocess, zipfile, hashlib, re
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'交付材料_MVTec_AD_20261205'
OUT.mkdir(exist_ok=True)
REPO='https://github.com/hellojean123/MVTec-AD-Anomaly-Detection'
RELEASE=REPO+'/releases/tag/bottle-data-models-v1'
base=json.loads((ROOT/'results/metrics/summary.json').read_text())
improved=json.loads((ROOT/'results/improvement_analysis/summary.json').read_text())

def document():
    d=Document()
    s=d.sections[0]
    s.page_width=Inches(8.5);s.page_height=Inches(11)
    s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
    for name in ['Normal','Title','Heading 1','Heading 2','Caption','Footer']:
        style=d.styles[name]
        style.font.name='Times New Roman'
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
        style.font.color.rgb=RGBColor(0,0,0)
        style.font.size=Pt(12)
        style.paragraph_format.line_spacing=1.1
        style.paragraph_format.space_after=Pt(6)
    d.styles['Title'].font.size=Pt(18)
    d.styles['Heading 1'].font.size=Pt(15)
    d.styles['Heading 2'].font.size=Pt(13)
    for name in ['Heading 1','Heading 2']:
        d.styles[name].paragraph_format.space_before=Pt(12)
        d.styles[name].paragraph_format.keep_with_next=True
    p=s.footer.paragraphs[0];p.alignment=1
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');p._p.append(fld)
    d.core_properties.author='MVTec AD 课程项目'
    return d

def p(d,text):
    para=d.add_paragraph()
    pos=0
    for match in re.finditer(r'https?://[A-Za-z0-9./_?=&%#:-]+',text):
        para.add_run(text[pos:match.start()])
        link=OxmlElement('w:hyperlink')
        link.set(qn('r:id'),d.part.relate_to(match.group(),RT.HYPERLINK,is_external=True))
        run=OxmlElement('w:r');t=OxmlElement('w:t');t.text=match.group();run.append(t);link.append(run);para._p.append(link)
        pos=match.end()
    para.add_run(text[pos:])
def h(d,text): d.add_heading(text,1)
def page(d,title): d.add_page_break();h(d,title)
def table(d,headers,rows,widths=None):
    t=d.add_table(rows=1, cols=len(headers));t.style='Table Grid'
    for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells=t.add_row().cells
        for c,v in zip(cells,row): c.text=str(v)
    for row in t.rows:
        for c in row.cells:
            for para in c.paragraphs:
                para.paragraph_format.space_after=Pt(4)
                for run in para.runs:run.font.size=Pt(10)
    if widths:
        t.autofit=False
        for row in t.rows:
            for cell,width in zip(row.cells,widths):cell.width=Inches(width)
    borders=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
    t._tbl.tblPr.append(borders)
    for c in t.rows[0].cells:
        shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'EEEEEE');c._tc.get_or_add_tcPr().append(shade)
    return t

def save(d,path):
    for style in d.styles:
        for border in style.element.xpath('.//w:pBdr'):
            border.getparent().remove(border)
    for para in d.paragraphs:
        if para.style.name=='Title':
            borders=OxmlElement('w:pBdr');bottom=OxmlElement('w:bottom');bottom.set(qn('w:val'),'nil');borders.append(bottom);para._p.get_or_add_pPr().append(borders)
    d.save(path)

slides=[
('01 研究目标与交付范围','只用正常图学习，测试时同时判断图片异常并定位缺陷。首期仅研究bottle。','开场先说明：这是无监督工业异常检测，不是用异常标签训练的分类器。共48组正式实验，另2组smoke不计入结论。','无需图；可从代表案例图截取一张示意'),
('02 数据集和无泄漏协议','209张正常训练图；83张测试图，其中20正常、63异常；63张掩码。','大破损20张、小破损22张、污染21张。训练仅使用train/good；异常掩码只用于评测。输入缩放与特征归一化均固定。','03_可视化结果/02_代表案例.png'),
('03 PatchCore原理','冻结ResNet18→局部多层特征→正常记忆库→最近邻异常距离。','layer2/3提取特征，1% coreset保留代表patch。缺陷patch不容易在正常库找到近邻，因此距离较大。图片分数采用原生9邻居重加权。','依据原理自行绘制流程图，引用PatchCore论文'),
('04 PaDiM原理','冻结ResNet18→多层拼接→随机100维→逐位置高斯→马氏距离。','layer1/2/3融合；每个位置跨正常图估计均值和协方差。它考虑特征方向的正常波动，并非只算欧氏距离。默认加0.01对角正则。','依据原理自行绘制流程图，引用PaDiM论文'),
('05 公平实验与指标','同backbone、相同嵌套子集、固定测试集；4比例×3种子×2方法。','训练样本数量为20、52、104、209。AUROC衡量排序；Pixel AP检查正像素检索；AUPRO衡量区域覆盖，FPR限制0.30。像素指标统一256网格。','04_实验记录/baseline_summary.json及improvement_summary.json'),
('06 基线比较','展示seed=0全样本基线，并与三种子均值分开。','seed=0：PatchCore Image/Pixel AUROC 1.0000/0.9781，PaDiM 0.9952/0.9806。不能将这一次PaDiM像素优势推广为稳定结论。','使用交付说明中的基线表自行绘表'),
('07 样本数量消融','PatchCore图像排序较稳定；PaDiM像素表现非单调。','PatchCore平均Pixel AUROC由0.9763升至0.9781。PaDiM 25%为0.9795、100%为0.9779；这是实测现象，不等于证明更多数据有害。','03_可视化结果/01_样本数量消融.png'),
('08 成功和失败案例','展示三类缺陷定位，也保留正常图高响应和污染类失败。','PatchCore较连续，PaDiM多局部峰。最高响应落在标注外是定位峰值失败，不等于缺陷完全漏检；没有阈值就不能声称某图必然误报。','03_可视化结果/02_代表案例.png和03_困难案例.png'),
('09 改进设计','OAS、10% coreset、384分辨率，独立改动。','新增6+6+12=24组，均为10%/100%及3种子。方案基于已看过的bottle测试现象，必须称为探索性改进，不宣称独立验证。','以三个分支图呈现改进矩阵'),
('10 改进结果与代价','384 PatchCore定位收益最大；OAS为负面结果。','全样本均值：PatchCore Pixel AP 0.6881→0.7391，AUPRO 0.9180→0.9467；推理1.79→2.42ms。OAS的PaDiM Pixel AP降至0.5537，完整保留。','03_可视化结果/04_改进结果对比.png'),
('11 可靠性与可复现性','5项测试通过，固定配置、逐组清单、指标重算、checkpoint与哈希齐备。','重算核验Image/Pixel AUROC，检查嵌套与共享子集。OAS与sklearn公式一致；AUPRO用8连通区域等权。50模型公开下载，含配置和SHA256。','模型下载页和实验记录审计文件'),
('12 结论与局限','本次bottle推荐PatchCore ResNet18 384输入1% coreset。','原始256仍为基线。没有跨类别确认或显著性检验；384也改变相对平滑尺度，不能将收益全部归因于细节。AI辅助开发与报告，不替代真实实验。','结尾附仓库与Release链接')]

d=document();d.add_heading('MVTec AD 项目交付与讲解说明',0)
p(d,'用途：交给PPT制作人、汇报人及最终提交接收者。阅读本文件即可知道讲什么、用什么图、交什么文件，以及如何取得模型。版本日期：2026年12月5日。')
h(d,'1. 接手后先做什么')
p(d,'先读本说明第3—4部分的结果，再按第5—7部分制作12页PPT。代码与PNG可直接转交；模型和数据通过已发布的GitHub Release下载，不必把约3.2GB资产重复塞进提交压缩包。')
table(d,['材料','位置或用途'],[
('交付及讲解说明','本Word文档，含逐页PPT建议与答辩口径'),('提交说明','提交说明.docx及提交说明.txt，可直接随附件提交'),('最终代码','02_最终代码.zip：源码、配置、报告、结果清单与测试'),('可视化','03_可视化结果：4张原始PNG，请直接插入PPT'),('实验记录','04_实验记录：CSV、JSON统计与核验记录'),('数据与模型','05_数据与模型下载说明.txt：公开下载链接及还原方法')],[1.6,4.9])
p(d,'仓库：'+REPO)
p(d,'模型与数据：'+RELEASE)
p(d,'交付口径：48组正式实验=原始24组+改进24组；50个模型checkpoint还包含2个smoke模型。不得把50说成50组正式研究实验。')

page(d,'2. 方法与实验协议')
table(d,['项目','执行配置'],[('数据','仅MVTec AD bottle；正常训练209；测试83；异常掩码63'),('环境','gpu228，物理GPU 4，NVIDIA H200；Python3.12、PyTorch2.9/CUDA12.8'),('Backbone','冻结timm resnet18.a1_in1k，ImageNet预训练；Anomalib2.2.0'),('PatchCore','layer2/3，局部池化，1% coreset，9邻居图片分数'),('PaDiM','layer1/2/3，100随机通道，逐位置高斯，协方差加0.01I'),('样本数量','10/25/50/100%，实际20/52/104/209；种子0/1/2'),('公平性','同种子共享嵌套子集；测试固定；训练只含正常图'),('分辨率','基线256；384变体的异常图回到256后评测，GT从原图最近邻缩放')],[1.3,5.2])
h(d,'用通俗语言解释算法')
p(d,'PatchCore是“保存正常局部外观，再找最近的正常参照”；PaDiM是“学习每个位置正常特征的均值和变化方向，再检查偏离程度”。两种方法都不需要用异常图片做梯度训练。')
h(d,'指标含义与讲解边界')
p(d,'Image AUROC：图片级异常分数能否把异常排在正常前面。Pixel AUROC：全测试集所有像素统一展平计算。Pixel AP：异常像素的平均精度。AUPRO：各8连通缺陷区域等权的覆盖率曲线面积，FPR限制0.30并归一化。均为越高越好。')
p(d,'AUROC=1不代表热力图完美，也不代表部署后零误报。单图推理时间使用batch=1、预热与CUDA同步，包含特征与异常评分，排除读盘及预处理。')

page(d,'3. 原始实验结果与样本数量结论')
table(d,['全样本seed=0','Image AUROC','Pixel AUROC','推理ms'],[['PatchCore','1.0000','0.9781','1.74'],['PaDiM','0.9952','0.9806','1.46']],[1.6,1.6,1.6,1.7])
p(d,'上表是单次基线；下表为3个种子的均值，二者不能混写。标准差保留在随附JSON、正式报告和图中。')
table(d,['比例','样本数','PC Image','PC Pixel','PD Image','PD Pixel'],[[f'{int(f*100)}%',int(209*f)]+[f"{next(r for r in base if r['method']==m and r['fraction']==f)[k+'_mean']:.4f}" for m in ['patchcore','padim'] for k in ['image_auroc','pixel_auroc']] for f in [.1,.25,.5,1.]],[.6,.6,1.3,1.3,1.3,1.4])
d.add_picture(str(ROOT/'results/figures/ablation.png'),width=Inches(6.3))
p(d,'图1　原始24组样本数量消融，误差线为样本标准差。')
p(d,'讲解结论：本类别中PatchCore较稳定；PaDiM定位指标不随样本数单调变化。100%样本集合相同，种子变化主要反映算法随机性与排列差异。仅有3次重复，尚未作统计显著性检验。')

page(d,'4. 探索性改进结果与推荐配置')
p(d,'全样本三个种子的均值；原始基线同样补算了Pixel AP和AUPRO。新增实验独立改变OAS、coreset比例或分辨率，不组合挑选最优配置。')
selected=[r for r in improved if r['fraction']==1.]
table(d,['配置','P-AUROC','Pixel AP','AUPRO','推理ms'],[[r['method']+' '+r['variant']]+[f"{r[k+'_mean']:.4f}" for k in ['pixel_auroc','pixel_ap','aupro_030']]+[f"{r['inference_ms_mean']:.2f}"] for r in selected],[2.1,1.1,1.1,1.1,1.1])
d.add_picture(str(ROOT/'results/improvement_analysis/comparison.png'),width=Inches(6.3))
p(d,'图2　全样本改进对比，误差线为三个种子的样本标准差。')
p(d,'推荐：PatchCore、ResNet18、384输入、1% coreset。Pixel AP提高5.10个百分点；细小破损Pixel AP从0.7711提高至0.8303，污染从0.5964提高至0.6450。该配置的Image AUROC仍为1.0。')
p(d,'负面结果：PaDiM-OAS整体退步；公式实现已与sklearn核对。收缩估计更稳定不保证异常排序更好。10% coreset仅小幅改善，记忆库约增大10倍。PaDiM384有定位收益，但checkpoint约168.49→365.75MiB。')
p(d,'限制：方案在观察过bottle测试集后提出，属于探索性；384输入也改变相对平滑范围。不得宣称跨类别通用提升、原论文同等复现或已证明统计显著。')

for start,title in [(0,'5. PPT第1—4页及讲稿'),(4,'6. PPT第5—8页及讲稿'),(8,'7. PPT第9—12页及讲稿')]:
    page(d,title)
    for name,content,talk,figure in slides[start:start+4]:
        d.add_heading(name,2)
        p(d,'页面内容：'+content)
        p(d,'讲解口径：'+talk)
        p(d,'图表或材料：'+figure)

page(d,'8. 失败案例、答辩与引用')
p(d,'代表案例图和困难案例图均使用全样本seed=0模型；改进柱图使用三个种子均值。热力图按每图自身范围着色，红色不是统一报警阈值，不能跨图比较绝对分数。')
table(d,['可核查现象','应如何解释'],[
('大破损、小破损及污染均有响应','展示代表图，同时指出热区与GT边界不完全重合。'),('PatchCore污染004/015峰值在GT外','峰值定位不可靠，不等同于整个缺陷都没找到。'),('PaDiM污染003/014峰值在GT外','原始困难案例，不能删除后只展示好看的图。'),('PaDiM存在6个异常—正常逆序对','污染003/012/019低于正常006/015；这是图片级排序错误。'),('正常图有红色高响应','每图色标和正常变异均可能造成相对高分；没有阈值就不能计算误报率。')],[2.5,4.0])
d.add_heading('常见问题的回答',2)
for text in ['为什么不是监督学习？拟合只使用正常图，异常标签和掩码只参与最终评测。','为什么原始模型不是最强大模型？主任务要求统一ResNet18，便于控制变量和解释两种建模方式。','为什么20张图也有较高指标？bottle是单类别，预训练特征已经具备表达能力；不能推广到所有工业场景。','OAS为什么失败？精确原因未验证；它优化协方差误差而非异常排序，稳定项也有变化，应保留为负面结果。','AI做了什么？辅助开发、环境排查、图表和文档；所有数值来自实际H200运行，算法核心复用Anomalib。']:
    p(d,text)
p(d,'参考来源：PatchCore，CVPR2022，https://arxiv.org/abs/2106.08265；PaDiM，https://arxiv.org/abs/2011.08785；MVTec AD，https://www.mvtec.com/research-teaching/datasets/mvtec-ad；Anomalib v2.2.0，https://github.com/open-edge-platform/anomalib/tree/v2.2.0。')

page(d,'9. 复现、权重还原与最终提交')
p(d,'最终代码运行环境为Linux/CUDA。推荐Python3.12，安装requirements.txt；具备GPU的接收者可按README从头复现。H200原目录为/ptpool/home/houjianan/mvtec_ad_anomaly_detection。接收者无需使用或取得项目所有者的SSH密钥。')
for command in ['pip install -r requirements.txt','python scripts/download_data.py','python -m pytest -q','CUDA_VISIBLE_DEVICES=0 python scripts/run_ablation.py','python scripts/plot_results.py','python scripts/audit_results.py','CUDA_VISIBLE_DEVICES=0 python scripts/run_improvements.py','python scripts/analyze_improvements.py']:
    p(d,command)
p(d,'下载权重：打开Release页选择需要的tar.gz；完整下载可用：')
p(d,'gh release download bottle-data-models-v1 --repo hellojean123/MVTec-AD-Anomaly-Detection --dir release_assets')
p(d,'下载全部资产后运行python scripts/verify_release_assets.py。模型包解压到项目根目录，保留results路径；数据包解压到data/mvtec_ad。完整权重为state_dict，不是可双击运行的独立模型。配置、权重与src/oas.py必须对应。')
p(d,'如只使用最终推荐模型，可下载resolution384-patchcore-seed0.tar.gz；该包包含10%和100%两个样本量的checkpoint。全样本权重路径为results/improvements/resolution384/patchcore_f1_s0/checkpoint.pt，对应配置configs/improvements/resolution384.json。不要把seed=0模型称为三种子集成。')
p(d,'提交前：检查02代码ZIP能解压；4张PNG能打开；README和两份实验报告齐备；模型链接在未登录状态可访问；PPT中所有数值标明单次/均值及样本比例。提交包不需要原样嵌入全部模型，下载链接和manifest已提供。最终PPT由接手者制作，本包没有成品PPT。')
save(d,OUT/'项目交付与PPT讲解说明.docx')

sub=document();sub.add_heading('MVTec AD 课程项目提交说明',0)
p(sub,'项目：基于PatchCore与PaDiM的工业无监督异常检测。研究对象：MVTec AD bottle。交付日期：2026年12月5日。')
p(sub,'已完成：原始样本数量消融24组、探索性改进24组，共48组正式实验；另外保留2组smoke。全部使用真实H200运行结果，五项测试通过。')
p(sub,'核心结论：本次bottle探索性结果推荐PatchCore、ResNet18、384输入、1% coreset。全样本三个种子的平均Image AUROC为1.0000，Pixel AUROC为0.9821，Pixel AP为0.7391，AUPRO@0.30为0.9467。OAS负面结果和失败案例完整保留。')
table(sub,['提交内容','附件或下载位置'],[('最终代码与报告','02_最终代码.zip；含源码、配置、测试和原始结果记录'),('可视化结果','03_可视化结果文件夹，4张PNG'),('实验统计与核验','04_实验记录文件夹'),('模型权重与数据','GitHub Release，共50个checkpoint及bottle原始数据'),('PPT制作及讲解交接','项目交付与PPT讲解说明.docx，含12页建议及讲稿')],[1.7,4.8])
p(sub,'代码仓库：'+REPO)
p(sub,'模型和数据下载：'+RELEASE)
p(sub,'模型较大，采用公开下载链接提交。每个模型包附配置、指标与样本清单；SHA256见manifest.json。下载后按代码仓库docs/released_assets.md还原。')
p(sub,'说明：原始基线固定256输入；384变体统一回256网格评测。改进在已观察的bottle测试集上探索，尚未开展跨类别确认和显著性检验。数据遵循CC BY-NC-SA 4.0，需保留署名及非商业使用限制。最终PPT由接手者依据交付说明制作。')
save(sub,OUT/'提交说明.docx')
text='\n'.join(para.text for para in sub.paragraphs if para.text)
(OUT/'提交说明.txt').write_text(text,encoding='utf-8')

with (OUT/'PPT逐页提纲与讲解要点.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['页码与标题','页面内容','建议讲解','图表来源']);w.writerows(slides)
visual=OUT/'03_可视化结果';visual.mkdir(exist_ok=True)
for source,name in [('results/figures/ablation.png','01_样本数量消融.png'),('results/qualitative/representative.png','02_代表案例.png'),('results/qualitative/hard_cases.png','03_困难案例.png'),('results/improvement_analysis/comparison.png','04_改进结果对比.png')]:shutil.copyfile(ROOT/source,visual/name)
(visual/'图表使用说明.txt').write_text('图01：原始24组消融，误差线为三种子样本标准差。\n图02及03：全样本seed=0；每行依次为原图、GT、PatchCore、PaDiM和两种叠加。每图独立色标，红色不等于确定缺陷。图03保留真实困难与定位失败。\n图04：全样本三种子均值及标准差，含OAS负面结果。\n图02和03包含MVTec AD图像衍生展示，引用数据集并保留CC BY-NC-SA 4.0说明。\n',encoding='utf-8')
stats=OUT/'04_实验记录';stats.mkdir(exist_ok=True)
for source,name in [('results/metrics/all_runs.csv','baseline_all_runs.csv'),('results/metrics/summary.json','baseline_summary.json'),('results/improvement_analysis/summary.json','improvement_summary.json'),('results/improvement_analysis/all_records.json','improvement_all_records.json'),('results/improvement_analysis/audit.json','improvement_audit.json'),('results/audit.json','baseline_audit.json'),('results/release_manifest.json','release_manifest.json'),('results/release_public_verification.json','release_verification.json'),('results/verification/improvement_tests.txt','tests.txt')]:shutil.copyfile(ROOT/source,stats/name)
(OUT/'05_数据与模型下载说明.txt').write_text('数据和全部50个模型：\n'+RELEASE+'\n\n推荐模型包：resolution384-patchcore-seed0.tar.gz\n全样本权重：results/improvements/resolution384/patchcore_f1_s0/checkpoint.pt\n对应配置：configs/improvements/resolution384.json\n\n所有包按项目根目录结构解压。共48个正式模型+2个smoke模型。SHA256见Release中的manifest.json。详细还原步骤见最终代码docs/released_assets.md。\n数据许可证：CC BY-NC-SA 4.0，https://creativecommons.org/licenses/by-nc-sa/4.0/\n',encoding='utf-8')
tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
if 'scripts/build_handoff.py' not in tracked:tracked.append('scripts/build_handoff.py')
with zipfile.ZipFile(OUT/'02_最终代码.zip','w',zipfile.ZIP_DEFLATED) as z:
    for relative in tracked:
        if not relative:continue
        file=ROOT/relative
        if file.is_file() and file.suffix not in ['.pt','.pth','.npz','.zip','.gz','.xz']:
            z.write(file,'MVTec-AD-Anomaly-Detection/'+relative)
(OUT/'00_请先阅读.txt').write_text('先读项目交付与PPT讲解说明.docx，再按PPT逐页CSV制作幻灯片。\n提交：02_最终代码.zip、03_可视化结果、提交说明和模型下载链接。\n本包含48组正式实验与全部真实统计，另有2个smoke模型。\n尚未制作成品PPT，需要接手者依照提纲完成排版与演讲练习。\n代码和模型下载地址已列入提交说明，模型较大不重复嵌入本包。\n',encoding='utf-8')
with zipfile.ZipFile(OUT/'02_最终代码.zip') as z:
    assert z.testzip() is None
    names=z.namelist()
    for required in ['src/runner.py','src/oas.py','configs/bottle.yaml','configs/improvements/resolution384.json','docs/experiment_report.md','docs/improvement_report.md','scripts/verify_release_assets.py']:
        assert 'MVTec-AD-Anomaly-Detection/'+required in names,required
    assert not any(n.endswith(('.pt','.pth','.npz')) for n in names)
assert len(list(visual.glob('*.png')))==4
for name in ['项目交付与PPT讲解说明.docx','提交说明.docx']:
    with zipfile.ZipFile(OUT/name) as z:
        assert z.testzip() is None
        assert RELEASE in z.read('word/_rels/document.xml.rels').decode()
(stats/'交付包结构核验.json').write_text(json.dumps(dict(code_zip_integrity=True,required_code_present=True,visualizations=4,formal_experiments=48,checkpoint_download_count=50,word_download_hyperlinks=True),ensure_ascii=False,indent=2),encoding='utf-8')
checks=[]
for file in sorted(OUT.rglob('*')):
    if file.is_file() and file.name!='文件校验SHA256.txt':
        checks.append(hashlib.sha256(file.read_bytes()).hexdigest()+'  '+file.relative_to(OUT).as_posix())
(OUT/'文件校验SHA256.txt').write_text('\n'.join(checks),encoding='utf-8')
archive=OUT.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for file in sorted(OUT.rglob('*')):
        if file.is_file():z.write(file,OUT.name+'/'+file.relative_to(OUT).as_posix())
print(OUT)
print(archive)
