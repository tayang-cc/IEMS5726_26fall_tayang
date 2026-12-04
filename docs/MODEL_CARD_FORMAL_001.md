# MiniMind-Travel formal-001

2026-12-05（Asia/Shanghai）。本项目真实全参数领域SFT产物，未公开发布。仅用于固定离线快照的北京单人一日、2–4景点工具规划实验；价格/营业时间未实时核实，景点间交通为项目估算，不用于真实预订或支付。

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

训练进程时间为2026-12-05 00:28:36至00:32:15（北京时间），219.4805秒，完成1000次有效更新，4000样本遍历、12,288,000计算token、1,419,690监督token，overflow跳过0。训练步计算平均0.1243秒、P95 0.1306秒；此步计时不含初始化、验证、保存和回传。CUDA分配峰值7,044,913,664 bytes，保留峰值7,392,460,800 bytes。

| checkpoint | GPU val masked-token NLL（200条） | 角色 |
|---|---:|---|
| group0 / epoch0 | 0.6947419968 | 官方起点副本 |
| group1 / epoch0 | 0.4753563383 | 首步SFT |
| group500 / epoch1 | 0.0239709947 | 第1 epoch |
| group1000 / epoch2 | 0.0192170819 | 第2 epoch，按val选中 |

首/末minibatch训练loss为0.7162213922/0.0058299890；前/后50组按监督token加权均值为0.1289154433/0.0096941904。以上均为teacher-forced token损失，完整规划结果须另看下节P4，不能互相替代。

## 本地文件与加载

本地完整run：`models/travel/formal-001/`。包含4个独立版本的推理weights.pth与完整FP32恢复resume.pth，以及配置、tokenizer、RNG/optimizer/scaler、源码、环境、stdout和事件日志；Mac回传80文件SHA256、4个推理模型及4个恢复模型strict-load均已通过。三个已更新版本分别覆盖全部90个参数的optimizer状态，step为1/500/1000且moments有限；89个推理tensor键的数值与官方起点不同。所有版本保留，step0不是自训权重。CUDA连续/断点等价尚未实测。

Mac CPU FP32对相同200条val实测masked-token NLL=0.019188189340436947，teacher-forced验证耗时114.7505秒。3条首调用探针都生成可解析的search_attractions调用，query分别为钟鼓楼、祈年殿、北京艺术博物馆。这份P3探针只测试首调用；随后实际完成的完整test见下节，原始P3证据不改写。

选中的推理文件：`checkpoints/group001000_epoch02_batch0000/weights.pth`，137,682,949 bytes。

SHA256：`ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`。

在项目根目录对同一val做本地CPU复验（用新RUN_ID保留旧结果）：

```bash
make p3-checkpoints
make p3-val RUN_ID=formal-local-check-02
make p3-verify RUN_ID=formal-local-check-02
```

这会计算200条val的NLL及最多3条真实首工具调用探针。模型收到system/user和工具schema，不会收到专家assistant答案；首调用探针不是端到端任务成功率。最终本机验证证据见`results/p3_formal/mac_validation.json`和`acceptance.json`。

## 独立完整任务结果（P4，2026-12-05）

固定test-001共200请求（170可行/30有证明无解）；Mac CPU FP32、greedy、相同
prompt/controller/工具预算，冻结代码a7a4311，未按test再调参或训练。

| 配置 | 可行成功 | 正确无解拒绝 | 全部正确 |
|---|---:|---:|---:|
| E0离线专家参考 | 170/170 | 30/30 | 200/200 |
| E1官方MiniMind | 0/170 | 0/30 | 0/200 |
| E2本模型 | 49/170（28.8%） | 23/30（76.7%） | 72/200（36.0%） |
| E3本模型+系统整理 | 49/170（28.8%） | 26/30（86.7%） | 75/200（37.5%） |

E3仅整理已观察到工具结果的终答，无新增模型调用、工具或solver；没有可行规划
增益，不能称额外SFT效果。E2工具JSON有效1010/1020、typed参数940/1020，但112/200
任务曾违反景点数量，说明协议学习和低token损失没有解决完整规划。平均/P95任务
时延7.8411/9.3680秒，不含加载/预热；仅代表本轮冻结离线任务，不外推通用能力。

真实800记录、2780事件重放和全部指标/失败分析见`results/p4_test/test-001/`；模型
文件和配置未改变。P5三景点现场示例实际成功（故宫博物院→中国国家博物馆→颐和园，
87.64元快照/估算总费用），同时保留两景点失败；Demo示例不替代全部test分母。

## 费用与许可

用户报告单价1.88元/小时并明确不设预算上限。训练进程时段折算约0.1146元；首次成功SSH观察至训练结束折算约3.4853元，后者包含准备时间且真实开机时刻未知。备份/回传和更早租用时间不包含在该数值中，最终账单未获取，不能将0.1146元称为总费用。用户已报告关闭实例，后续验证在Mac完成。

官方MiniMind代码与权重card声明Apache-2.0，ChinaTravel快照/衍生数据归属和CC BY 4.0要求见THIRD_PARTY_NOTICES.md。Agent-STAR仅参考方法，没有使用其代码、权重或长程训练集。本模型/数据的外部发布仍需用户授权；课程源码ZIP不包含权重、恢复状态和视频。
