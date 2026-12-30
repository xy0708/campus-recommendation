# 校园社群推荐与内容审核

人工智能课程综合项目，基于教师提供的校园社群工程实现。

## 运行

Python 3.12。

```powershell
python -m pip install -r requirements-dev.txt
python run.py --check
python run.py
```

访问 http://127.0.0.1:8000 ，演示用户为 `u0001` 至 `u0320`。默认离线规则审核。8000 端口被占用时，可用 `python run.py --port 8001`，或设置环境变量 `CAMPUS_PORT`。`--check` 只检查 Python 版本和依赖，不启动服务。

本机已配置官方DeepSeek的Claude客户端时，可复用配置：

```powershell
python run.py --deepseek
```

其他电脑使用环境变量配置，示例见 `.env.example`。密钥不写入仓库。

## 实验与测试

```powershell
python scripts/experiments.py
python -m pytest tests -q
```

真实模型评估需先设置 `LLM_BACKEND`、`LLM_API_KEY`、`LLM_MODEL`，再运行：

```powershell
python scripts/experiments.py --only llm --live
```

单独复现实验可使用 `--only supervised`、`cluster`、`recommend` 或 `performance`。默认实验不访问在线模型。

## 目录

- `ml/`：分类、聚类、推荐、审核接口
- `app/`：Web页面与服务
- `data/`：教师合成数据
- `baseline/`：原始算法、教师结果
- `reports/baseline/`：本机复现的基线
- `reports/experiments/`：调参日志、对比结果、曲线和划分文件
- `tests/`：算法性质、异常降级和接口测试
- `docs/修改记录.md`：缺陷、修正及评估口径

## 当前结果

- 逻辑回归：测试集Macro-F1约0.9216，固定分层划分，测试集不参与调参。
- SocialMF冷启动P@10：原版0.01，修正后0.03；组合方案0.02，整体P@10约0.2128。
- DeepSeek：40条分层合成样本，Accuracy为0.975，实际调用40条，无降级。

完整结果以JSON为准。预置数据和随机种子不变时可复现算法指标；耗时取决于机器环境。

## 交付材料

`deliverables/` 包含实验报告PDF和Word、答辩PPT、3分10秒带字幕新版界面讲解视频（中文AI配音）、讲稿及队友说明。

补充复测与实际HTTP性能：`python scripts/finish_experiments.py`。最终分工比例经双方确认：何晨旭 60%，陈浩坚 40%；交接说明见 `docs/队友操作说明.md`。

重建材料：安装 `requirements-artifacts.txt` 和 npm 依赖，运行 `scripts/build_deliverables.py`、`scripts/build_slides.cjs`。视频源画面为实际页面截图，未包含个人密钥。
