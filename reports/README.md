# reports 目录索引

本文件说明 `reports/` 下已有实验输出文件的用途，便于答辩和复现时定位。文件内容以仓库中的原始 JSON、Markdown 和图片为准，本索引不修改任何实验结果。

## 一、目录分组

- `reports/` 根目录：8 个 JSON/Markdown 文件，与 `baseline/teacher_reports/` 下同名文件内容一致，保留作教师基线对照。
- `reports/baseline/`：本机使用 `baseline/` 原始算法复现得到的基线结果。
- `reports/experiments/`：调参日志、最终结果、稳定性实验、性能实验、大模型评估、收敛曲线和划分文件。

## 二、根目录与 baseline

两组目录结构相同，均包含以下四类结果的 JSON 与 Markdown 版本：

| 文件 | 用途 |
|---|---|
| `supervised.json` / `supervised.md` | 有监督分类（逻辑回归、KNN、朴素贝叶斯、决策树）的 Accuracy、Macro-F1 与耗时 |
| `cluster.json` / `cluster.md` | K-Means 在不同 k 下的 silhouette、inertia 与最优 k |
| `recommend.json` / `recommend.md` | popularity、ItemKNN、MF、SocialMF 的 P@10、R@10 与冷启动指标 |
| `llm.json` / `llm.md` | 审核模块 Accuracy、Macro-F1、证据回溯条数与耗时 |

根目录文件与 `baseline/teacher_reports/` 同名文件一致；`reports/baseline/` 是本机复现结果，请勿将两者混用。

## 三、experiments 目录

| 文件 | 用途 |
|---|---|
| `dataset.json` | 数据规模、标签分布、噪声标记数量、数据文件 SHA-256 与运行环境 |
| `logreg_search.json` | 逻辑回归的 24 组学习率、L2 与轮数搜索结果及损失记录 |
| `logreg_convergence.png` | 逻辑回归搜索/训练过程中的损失曲线 |
| `supervised_final.json` | 有监督模型最终选择、验证集结论、测试集指标与测试集编号 |
| `kmeans_search.json` | K-Means 的 k 与随机种子搜索日志（18 次运行） |
| `kmeans_final.json` | 最终 k 值、各 k 的均值、标准差、稳健分数与选择规则 |
| `kmeans_convergence.png` | K-Means 迭代收敛曲线 |
| `recommend_final.json` | 推荐算法对比、SocialMF 改进结果与 alpha 搜索记录 |
| `recommend_split.npz` | 推荐实验使用的训练/测试矩阵（`train`、`test`，均为 320×60 float32） |
| `recommend_comparison.png` | 推荐算法指标对比图 |
| `stability_classification.json` | 固定参数后更换分层切分随机种子的分类稳定性结果 |
| `stability_recommendation.json` | 固定 alpha 后更换外层随机种子的推荐稳定性结果 |
| `performance.json` | 进程内推荐耗时对比（before、batch_precomputed、cache_hit，各 300 次） |
| `http_performance.json` | 本机实际 HTTP 请求的优化前后耗时与批量请求对比 |
| `llm_evaluation.json` | 40 条分层样本上原始规则、修正规则与 DeepSeek 的审核对比 |
| `verification.json` | 测试命令与通过情况、页面验收项和演示视频说明 |

## 四、复现入口

- 实验脚本：`scripts/experiments.py`；补充复测与 HTTP 性能：`scripts/finish_experiments.py`。
- 数据集生成与基线训练：`scripts/gen_data.py`、`ml/train.py`，原始教师代码在 `baseline/`。
- 评估口径、已知限制与修改原因见 `docs/修改记录.md`。
