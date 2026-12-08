# MiniMind-Travel formal-001

## 起点与配置

- 唯一训练起点：官方MiniMind-3 Dense `full_sft_768.pth`，63,912,192唯一参数；768 hidden、8层、6400词表，架构/tokenizer/chat template保持原样。
- 官方base SHA256：`5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0`。
- 官方权重revision：`edba70ec15e06bc4280fbb96ac3383d73a7eab91`；MiniMind源码commit：`96de8920ad12d888fb5c1c8ab4a42065f4c2ed98`。
- 本轮训练代码包commit：`25e08bcaf224fa7f012de6e10e15c2034e1e0850`，打包时clean；精确运行源码、依赖和配置同时保存于run/provenance及context.json。
- formal-v1：2000 train/200 val/200隔离test请求，seed42；不含test SFT，训练和选模不读test。源快照/分组和局限见DATA_CARD.md。
- 正式数据manifest SHA256：`3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05`。
- 2epochs、batch4、accumulation1、3072 tokens、AdamW LR1e-5、warmup5%、weight_decay0.01、grad_clip1、原生BF16，FP32参数更新。没有Pretrain、tokenizer训练或RL。
- 环境：AutoDL RTX4090 24GB，Python3.12.3、PyTorch2.6.0+cu124、CUDA12.4；完整61包版本和安装哈希保存在environment_installation。Mac推理使用独立requirements-mac.lock。

## 真实训练结果

完成1000次有效更新，4000样本遍历、12,288,000计算token、1,419,690监督token，overflow跳过0。

| checkpoint | GPU val masked-token NLL（200条） | 角色 
|---|---:|---|
| group0 / epoch0 | 0.6947419968 | 官方起点副本 |
| group1 / epoch0 | 0.4753563383 | 首步SFT |
| group500 / epoch1 | 0.0239709947 | 第1 epoch |
| group1000 / epoch2 | 0.0192170819 | 第2 epoch，按val选中 |

## 本地文件与加载

本地完整run：`models/travel/formal-001/`。包含4个独立版本的推理weights.pth与完整FP32恢复resume.pth，以及配置、tokenizer、RNG/optimizer/scaler、源码、环境、stdout和事件日志；Mac回传80文件SHA256、4个推理模型及4个恢复模型strict-load均已通过。三个已更新版本分别覆盖全部90个参数的optimizer状态，step为1/500/1000且moments有限；89个推理tensor键的数值与官方起点不同。

在项目根目录对同一val做本地CPU复验（用新RUN_ID保留旧结果）：

```bash
make p3-checkpoints
make p3-val RUN_ID=formal-local-check-02
make p3-verify RUN_ID=formal-local-check-02
```

这会计算200条val的NLL及最多3条真实首工具调用探针。模型收到system/user和工具schema，不会收到专家assistant答案；首调用探针不是端到端任务成功率。最终本机验证证据见`results/p3_formal/mac_validation.json`和`acceptance.json`。

| 配置 | 可行成功 | 正确无解拒绝 | 全部正确 |
|---|---:|---:|---:|
| E0离线专家参考 | 170/170 | 30/30 | 200/200 |
| E1官方MiniMind | 0/170 | 0/30 | 0/200 |
| E2本模型 | 49/170（28.8%） | 23/30（76.7%） | 72/200（36.0%） |
| E3本模型+系统整理 | 49/170（28.8%） | 26/30（86.7%） | 75/200（37.5%） |

