import sys,json,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
OUT=ROOT/'deliverables';OUT.mkdir(exist_ok=True)
def load(n):return json.loads((ROOT/'reports/experiments'/f'{n}.json').read_text(encoding='utf-8'))
sup=load('supervised_final');km=load('kmeans_final');rec=load('recommend_final');llm=load('llm_evaluation');perf=load('http_performance');stab=load('stability_recommendation');cls=load('stability_classification');data=load('dataset')
d=Document();sec=d.sections[0]
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
s=d.styles['Normal'];s.font.name='Times New Roman';s.font.size=Pt(12);s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'宋体');s.paragraph_format.space_after=Pt(6)
for n in ['Title','Heading 1','Heading 2']:
 s=d.styles[n];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0);s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'黑体');s.font.size=Pt(18 if n=='Title' else 15 if n=='Heading 1' else 12)
for border in d.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
f=sec.footer.paragraphs[0];f.alignment=1;e=OxmlElement('w:fldSimple');e.set(qn('w:instr'),'PAGE');f._p.append(e)
def p(t):d.add_paragraph(t)
def h(t):d.add_heading(t,1)
def page(t):d.add_page_break();h(t)
def table(head,rows):
 t=d.add_table(rows=1,cols=len(head));t.style='Table Grid'
 for c,v in zip(t.rows[0].cells,head):c.text=str(v)
 for row in rows:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for i,r in enumerate(t.rows):
  for c in r.cells:
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(3)
    for run in para.runs:run.font.size=Pt(9);run.bold=i==0
 return t
def image(n):d.add_picture(str(ROOT/'reports/experiments'/n),width=Inches(6.2))
d.add_heading('校园社群推荐与内容审核平台\n综合项目实验报告',0)
p('人工智能课程综合项目\n2025级计算机科学与技术二班\n何晨旭 2025404030406\n陈浩坚 2025404030303\n2026年12月16日')
h('摘要')
p('本项目在教师给定的合成数据与工程上，完成分类调参、用户分群、推荐对比、国产大模型审核和接口优化。重点修正逻辑回归梯度尺度、社交正则方向、已读候选过滤和审核证据定位。实验保留参数、随机种子及原始结果。在线采用DeepSeek，离线保留规则降级，推荐理由由真实交互、相似度和发布记录生成。')
p('首轮复现SocialMF冷启动P@10约0.01，修正后升至0.03；组合策略整体P@10达到0.2128，但冷启动仅0.02，未超过ItemKNN。40条分层合成文本在线审核准确率0.975，无降级。实际HTTP优化前后P95为35.03 ms和31.86 ms。结果说明，代码、指标和证据需要分别核验，不能只报告最优数字。')
p('关键词：校园社群；推荐系统；社交正则；内容审核；DeepSeek；证据回溯')
page('1 系统与数据')
p('系统包含登录、发布、推荐流和审核记录四页。演示用户按编号进入系统；发布内容审核为normal后进入新内容池，其他类别拦截。推荐候选排除训练已交互物品，展示可核验依据。新内容使用近期发布策略展示，明确标注approved_recent，不冒充协同过滤预测。')
table(['模块','职责'],[['data/','教师合成CSV、固定ID'],['ml/','分类、聚类、推荐、审核客户端'],['app/service.py','批量分数、TTL缓存、SQLite持久化'],['app/main.py','HTTP输入校验与接口'],['app/static/','四页面、JSON与证据展示']])
table(['数据','条数'],list(data['rows'].items()))
p('分类采用二元字符特征，先分层划分再仅在训练集建立词表。标签为normal、ad、abuse、privacy。验证、测试遇到未知字符时忽略。参数选择后用训练与验证集合并重训，测试集不参与参数选择。CSV的SHA-256、Python及NumPy版本保存在dataset.json。')
p('label_source没有同一文本的两份独立标签，不能直接计算Cohen’s kappa；is_noise只标记抽中交互，没有真正改成误点。context的is_weekend实际由晚间条件生成，已修正生成脚本，分开计算is_evening与真实星期。本轮保留原始CSV，避免改变复现条件。模板合成文本在随机切分之间可能重复，结果不能外推为真实校园泛化能力。')
page('2 实现问题与修正')
table(['位置','原问题','修正'],[['逻辑回归','权重梯度未除以样本数','使用平均梯度，记录损失'],['SocialMF','社交正则向增加差异方向更新','改为减去差异梯度'],['推荐接口','返回R[i,j]>0的已读项','候选改为R[i,j]=0'],['审核客户端','固定取前12字、异常默认normal','严格校验、重试和可见降级'],['K-Means','重复拟合、初始标签可能提前停止','每组一次拟合，记录迭代'],['发布流程','未入池、重启后丢记录','SQLite持久化与缓存失效'],['前端','原文直接拼接HTML','转义并显示证据索引']])
p('SocialMF目标包含αΣWᵢⱼ‖Pᵢ−Pⱼ‖²。原实现把差异方向加到Pᵢ，导致相邻用户进一步分离；符号修正后才与最小化目标一致。常数系数可并入学习率，但更新方向不能反转。修正版仍只利用正交互，缺少负反馈是其能力边界。')
p('平均交叉熵的梯度为Xᵀ(P−Y)/n。原权重更新没有除以n，偏置却使用均值，尺度不一致。修正后用“重复训练样本不改变平均梯度更新”的性质测试验证。另测试了社交距离下降、K-Means目标单调、未读过滤、缓存失效、发布入池与重启保留。')
table(['接口','输入与输出'],[['POST /api/login','user_id → 演示用户'],['POST /api/publish','用户、原文、分类 → 审核结果'],['GET /api/recommend','用户、k → 未读推荐'],['POST /api/recommend/batch','最多100个用户 → 多用户结果'],['GET /api/audit','审核记录、原文证据及来源'],['GET /api/stats','模型、数据规模、缓存和阶段P95']])
p('演示编号登录不是生产密码认证。audits表保存用户、原文、审核JSON和时间；posts只保存审核通过内容。当前版本服务于本地课程演示，没有生产级权限隔离、速率限制或风险处置流程。')
page('3 超参数与分群')
p('分类采用种子7的60/20/20分层划分，分别540/180/180条。网格为lr=0.1/0.3/0.5，L2=0/0.001/0.01/0.1，epochs=200/400，共24组。每组保存验证指标、耗时和完整损失序列。')
p('验证Macro-F1距最佳不超过0.005时，优先更少轮数，再优先更强正则。选定lr=0.1、L2=0.1、epochs=200。最终方案不必追逐单次最高分，还应考虑训练代价、复杂度和波动；本次恰好选到最佳验证分数的并列方案。')
image('logreg_convergence.png')
table(['模型','测试Accuracy','测试Macro-F1'],[[k,f"{v['accuracy']:.4f}",f"{v['macro_f1']:.4f}"] for k,v in sup['test'].items()])
p('固定参数后，切分种子7/19/42的Macro-F1分别为'+ '、'.join(f"{r['macro_f1']:.4f}" for r in cls['results'])+'。复测不再据测试结果选参。旧基线和新实验的特征、切分协议不同，不能把全部变化归因于梯度修正。')
page('4 K-Means分群')
p('320名用户的60维交互向量先做L2归一化，再搜索k=2/3/4/5/6/8、种子7/19/42，共18组。保存inertia曲线、终止轮数、轮廓系数。按轮廓系数均值减去0.5倍标准差选择，兼顾分离度与初始化稳定性。')
image('kmeans_convergence.png')
table(['k','轮廓系数均值','标准差'],[[r['k'],f"{r['mean']:.4f}",f"{r['std']:.4f}"] for r in km['grid']])
p('最终k=2，轮廓系数均值约0.1433。分离度不强，可以作为探索性分群，不能直接解释为两个清晰兴趣群体，也不能把标签当成院系或社团。任务书参考值和本机复现不完全相同，本机结果以reports/baseline/cluster.json为准，不为了接近参考值修改结果。')
page('5 推荐对比与冷启动')
p('按用户留出20%正交互，种子42；候选排除训练已读。训练交互少于3次为冷启动，当前20人。α在外层训练集内部用种子43验证0/0.05/0.2/0.6，选定后才评价外层测试。')
table(['算法','P@10','R@10','冷启动P@10'],[[r['model'],f"{r['p10']:.4f}",f"{r['r10']:.4f}",f"{r['cold_p10']:.4f}"] for r in rec['results']])
image('recommend_comparison.png')
p('原SocialMF复现冷启动0.01，符号修正后0.03，但仍低于ItemKNN的0.045。冷用户交互少，潜向量受初始化影响，社交连边也不等于相同兴趣。组合方案采用归一化社交项和邻居传播，冷用户结合热度；整体P@10为0.2128，冷启动却仅0.02。线上仍选用稳定且便宜的ItemKNN，不将组合方案宣传为全面改进。')
page('6 稳定性与消融')
summary=[]
for name in ['itemknn','mf_no_social','social_fixed','social_no_edges','combined']:
 rows=[r for r in stab['results'] if r['model']==name]
 summary.append([name,f"{statistics.mean(r['p10'] for r in rows):.4f}",f"{statistics.mean(r['cold_p10'] for r in rows):.4f}"])
table(['模型','三种子平均P@10','平均冷启动P@10'],summary)
p('固定α=0.6，外层切分和初始化种子取7/19/42。去除全部社交边时，SocialMF与同种子MF指标一致；保留社交边时，冷启动分别为0.035/0.025/0.03，均高于无边的0.02。这支持正确方向的社交项有一定帮助，但不足以证明优于物品协同过滤。')
p('组合方案冷启动均值约0.0267，低于修正版SocialMF的0.03。组合权重没有经过独立搜索，当前消融暴露了局限。后续应在训练内部验证邻居质量和权重，并加入完全无交互的新用户，而不是继续在同一测试集上调权重。')
p('冷用户20人使P@10分母为200，额外命中1个物品就变化0.005。因此小幅变化应结合绝对命中数量理解。这里保留逐种子结果和均值，不根据三次运行宣称统计显著。合成机制带有群偏好、热度与社交影响，算法可能只是在恢复生成规则。')
page('7 大模型审核与证据')
p('在线后端使用DeepSeek，实际模型deepseek-flash。密钥只在进程内读取，未写入代码、日志或交付包。三种后端统一用同一40条样本，每类10条，与教师200条基线分开评价。')
table(['后端','Accuracy','Macro-F1','降级次数'],[[r['name'],f"{r['accuracy']:.4f}",f"{r['macro_f1']:.4f}",r['fallback_count']] for r in llm['results']])
p('输出包含label、confidence、evidence。校验JSON类型、标签枚举、数值范围和原文连续子串。失败最多重试2次，总共至多3次，随后规则降级，并显示source、fallback、attempts。normal无违规片段。置信度未经校准，不解释为真实风险概率。')
live=next(r for r in llm['results'] if r['name']=='deepseek_live');ex=next(x for x in live['predictions'] if x['label']=='ad')
p('样例原文：'+ex['text']);p('返回：'+json.dumps({k:ex[k] for k in ['label','confidence','evidence','source','evidence_start','evidence_end']},ensure_ascii=False))
p('固定截取前12字也能满足“出现在原文中”，只检查子串会误导。另检查片段是否覆盖对应风险关键词：原版约0.5185，改版和在线模型均为1.0。这只是词面诊断，不能代替语义审核。在线40条的31条非normal预测均可定位证据，无降级。')
p('页面实测广告文本“专业代写作业，包过，加微信领取资料”返回ad并拦截；正常自习内容返回normal并入池；另一用户可看到新内容及post_id依据。演示视频使用实际页面截图与结果讲解。')
page('8 HTTP性能与验收')
table(['模式','P50/ms','P95/ms','20用户逐次P95/ms','批量P95/ms'],[[r['mode'],f"{r['p50_ms']:.2f}",f"{r['p95_ms']:.2f}",f"{r['20_users_single_p95_ms']:.2f}",f"{r['20_users_batch_p95_ms']:.2f}"] for r in perf['results']])
p('实际localhost TCP/HTTP顺序请求，每种模式预热100次，再测200次；优化模式为热缓存，不代表所有生产请求都能命中。批量请求含20人，重复20轮。原始延迟保存在http_performance.json。')
p('启动时批量计算分数，按版本、用户和k缓存，TTL为60秒，合规发布后版本递增并清空缓存。在线大模型不进入推荐请求路径。分数计算、排序解释和服务总耗时分别采样，各阶段P95不能直接相加。HTTP还包含连接、调度与序列化等开销。')
p('本机HTTP P95从35.03 ms降至31.86 ms，约下降9.0%；P50约减半。优化模式下，20用户逐次请求P95为346.31 ms，批量为40.39 ms。服务内计算节省明显，但端到端尾延迟没有同比下降，小数据下其他成本不可忽略。')
table(['阶段','优化前P95/ms','优化后P95/ms'],[[k,perf['results'][0]['phase_p95_ms'].get(k,'—'),perf['results'][1]['phase_p95_ms'].get(k,'—')] for k in ['score','ranking_explanation','total','cache_hit']])
p('11项自动测试通过；页面验收覆盖登录、拦截、发布、另一用户推荐、JSON展开及审核记录。SQLite重启持久化和缓存失效由自动测试验证。异常重试测试使用故障注入，不需要真实网络失效来触发。')
page('9 复现与分工')
table(['项目','命令或文件'],[['运行','python run.py；本机在线：python run.py --deepseek'],['首轮实验','python scripts/experiments.py'],['补充实验','python scripts/finish_experiments.py'],['在线评估','配置LLM环境变量后，加 --only llm --live'],['测试','python -m pytest tests -q'],['结果','reports/experiments/*.json、recommend_split.npz']])
p('建议现场复现两处：重复训练样本验证平均梯度；按固定留出集复现SocialMF符号修正前后对比。大部分算法实验不需要密钥，在线审核会产生实际API调用。交接包不含个人API密钥。')
table(['成员','当前实际记录','当前贡献'],[['何晨旭','实现、实验运行、材料整理','100%'],['陈浩坚','仓库维护与版本提交（待交接）','0%（完成后更新）']])
p('当前表格按已有记录填写，队友完成实际工作后再调整分工与占比。Git历史保留教师起点、功能改动和实验提交；两人交错合计至少40次仍需实际协作完成，不能通过转存现成代码代替。具体任务及命令见队友操作说明。')
p('本项目的主要认识是：公式正确不代表代码更新方向正确，证据属于原文不代表支持标签，缓存计算更快也不代表HTTP尾延迟等比例下降。当前保留不理想的组合结果和数据限制，后续应优先完善独立标注、真实冷启动及更大负载评价。')
d.save(OUT/'实验报告.docx')
(OUT/'汇报数据.json').write_text(json.dumps({'classification':sup,'clustering':km,'recommendation':rec,'llm':[{k:v for k,v in r.items() if k!='predictions'} for r in llm['results']],'http':[{k:v for k,v in r.items() if k!='raw_ms'} for r in perf['results']],'ablation':summary},ensure_ascii=False,indent=2),encoding='utf-8')
print('generated')
