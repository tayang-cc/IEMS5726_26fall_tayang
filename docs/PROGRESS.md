# 项目进度

最后更新：2026-12-05（Asia/Shanghai）。**P0、P1验收通过；P2独立GPU smoke按用户要求跳过；P3正式SFT、全量回传与Mac验证技术验收通过。** 最终云账单待补；P4完整任务评估和P5应用尚未完成。用户已关闭实例，后续使用本地模型。第1–7节保留各阶段当时的检查记录，最新结果见第8节；仅记录已发生的运行。

## 当前约束

- 官方MiniMind-3 Dense full_sft为唯一训练起点，仅全参数领域SFT。
- 没有Pretrain、tokenizer训练、任何RL或奖励模型；用户已自行启动AutoDL并授权正式SFT，不设预算上限，单价1.88元/小时；已完成2000条/2epoch全参数SFT，尚未远端推送或发布。
- 机器实测M1 Pro、32GiB；Mac CPU FP32默认推理，本轮训练实际只在获授权的AutoDL RTX4090上进行。
- 首城北京，单人一日、2–4景点，已有100个POI；未扩大到酒店/多城/订票。

## 1. 工作区与本地环境检查：完成

- [x] 完整阅读PROJECT_SPEC.md的277行。
- [x] 提取课程PDF全部13页，并渲染逐页查看，包括交付、评分、架构示例、VeriGuide。
- [x] 初始仅有两份文档，没有应用代码、环境、数据或权重；原件保持不变，SHA256入验收记录。
- [x] 识别继承Downloads的无关Git仓库并隔离；项目独立仓库分支codex/p0-source-audit，父仓库不动。
- [x] 建立独立Python3.12.16 .venv、Mac专用43包锁文件；系统Python/conda不改。
- [x] torch2.6.0、transformers4.57.6、datasets3.6.0、MPS可用性等实际检查；环境记录不保存序列号/UUID/凭据。
- [x] 解决Arrow26/NumPy1.26不兼容，固定Arrow19.0.1；uv pip check通过。

## 2. 上游源码、数据、权重和许可证：完成

- [x] 锁定3个GitHub commit及10个HF revision；公开访问状态、完整文件清单/大小/LFS哈希已落盘。
- [x] MiniMind必要源码/tokenizer精确vendor，保留Apache许可证；12个非空选中文件哈希通过。
- [x] 下载官方full_sft_768.pth，137,683,346 bytes，SHA256与官方相同。
- [x] ChinaTravel独立Sandbox中文raw ZIP及132个成员逐一官方SHA256校验；10城市3413景点字段/计数审计。
- [x] P0核实北京335条、关键字段无缺失、12类、无跨夜时段；中央范围247候选。P1随后冻结100条子集，见第6节。
- [x] 核实停留单位为小时、价格为元；交通是离线估算，非真实路线时间矩阵；缺CRS/逐POI更新时间等记录局限。
- [x] ChinaTravel代码MIT、数据CC BY 4.0分开记录；Agent-STAR根代码许可未明确，数据card MIT、模型other不能混用。
- [x] Agent-STAR公开需求17,594条及子集实际审计，无conversations；只参考采样/可行性思路，不复用长程数据/代码/权重。
- [x] 补充THIRD_PARTY_NOTICES.md与来源锁。

## 3. Mac本地推理与原生协议：完成

- [x] CPU FP32 strict-load成功；唯一参数63,912,192；没有missing/unexpected keys。
- [x] CPU、MPS FP32、MPS FP16均完成离线短中文生成与真实tool-call输出/解析。
- [x] 原始prompt、生成token IDs、文本、耗时、RSS/MPS采样内存和配置存results/p0。
- [x] 当前两个短探针CPU约82–89 tok/s，MPS约13–16 tok/s；先默认CPU。没有将此写作完整任务平均/P95。
- [x] 实际SFTDataset读取1条序列化fixture；402 tokens含空思考，移除后390，无截断。
- [x] assistant工具调用/终答被监督；system/user/tool/padding屏蔽；实际无梯度forward与独立shifted CE一致；6个解析负例拒绝。
- [x] train_full_sft.py --help实际执行；默认pretrain、相对输入路径、strict=False和覆盖保存的风险已记录。未训练。

## 4. 实施计划与目录结构：完成

- [x] IMPLEMENTATION_PLAN.md给出P1–P7的模块、依赖、日期、测试、Go/No-Go、降级与交付要求。
- [x] source_code/的P1数据/环境/训练loader/测试已实现；application及P4/P5目录仍明确标注预留。
- [x] Makefile/README提供实际可执行的下载、离线推理、协议检查和P0验收入口。
- [x] P0时自训模型链接明确“尚未训练/发布”；后续已更新为真实formal-001本地路径，仍未发布，没有虚假URL。
- [x] 版本化训练权重、恢复状态/RNG、配置/tokenizer、Mac回传/SHA256、真实费用记录列为P2硬门槛。

## 5. P0验收与持续记录：完成

`make p0-verify`通过，详见 `results/p0/acceptance.json`：32下载资产、12上游选中文件、10HF锁定元信息、132沙盒成员、CPU/MPS/协议证据核验。`make compile`与43包依赖检查通过。

最终CLI复验：`make protocol-check RUN_ID=p0-final-check`、`make smoke-cpu RUN_ID=p0-final-check`；新结果存在本机results/local，不覆盖原P0证据。EXPERIMENTS.md记录已执行P0命令，未来训练/val/test逐次追加。

### 已解决问题

| 问题 | 处理 |
|---|---|
| 系统/conda Python版本不适合作统一基线 | 独立3.12 .venv |
| GitHub API限流、完整克隆慢 | 连接器固定commit获取原文、校验blob；MiniMind核心vendor |
| 自动选到Arrow26导致实际import失败 | 固定19.0.1并重测 |
| query数据不含POI | 找到并锁定官方Sandbox |
| MPS不一定更快 | 实测后选CPU默认 |

## 6. P1环境、数据与监督验收：完成

1. 已构建北京100 POI（文化55/自然32/艺术13）和9900条明确标注的估算交通边；逐行来源/转换/排除原因保存。68条上游零价保留未核实标识；SQLite3.53.1下两次重建字节一致。
2. 已实现Pydantic Task/三工具、不可放宽的原始约束、最多5调用、明确错误/重复/超时；增加可选名称query让模型真实检索ID。独立solver只用于离线专家，runtime工具不调用solver，validator接受多个合法路线。
3. 已实现FixedSFTDataset薄包装，固定保留空思考标签、拒绝原始控制标记和静默截断，不改vendor/tokenizer/template。120条逐token mask全部通过；最长训练样本的官方权重无梯度forward与独立shifted CE一致。
4. 已生成100条完整train（70常规/15修复/15可证明无解）、20条val、20条初始test任务。先按规范化请求/必访锚点/相同专家目标集合归组split，再语言表达和错误修复；train8模板，val/test各2个独立模板。所有规定重叠检查为0。
5. train/val共498个工具事件逐项重放一致，102条可行轨迹独立验证、18条无解有全局下界证明；test仅有请求与隔离oracle，17可行/3无解被独立检查，没有test SFT或模型test推理。这些是专家数据一致性，不是模型准确率。
6. 完整轨迹最大2761 tokens，train P50/P95/P99=2456/2694.35/2725.36；压缩schema/响应后仍需3072。768/1024/1536/2048会截断全部train/val，禁止如此训练。候选smoke配置batch4/1epoch/LR1e-5，尚未执行。
7. 39项边界/集成/可复现/注入/隔离测试全部通过，47包依赖检查与compile通过。Pydantic2.11.5及依赖共4个新增包版本已锁定；P0原43包锁保留。
8. regular/repair/infeasible三个CLI专家演示已实机运行，实际工具事件另存results/local/p1-fresh-demo；明确producer为专家，没有冒充模型推理。

P1完整验收证据：results/p1/acceptance.json、tests.json、split_replay_report.json、token_mask_report.json、snapshot_manifest.json、dataset_manifest.json及原始/渲染样本。全量数据位于本机data/processed与data/splits，SHA256与重建脚本均保存；细节见DATA_CARD.md。

### P1当时的局限与调整（正式数据更新见第8节）

- 本轮100条为smoke，全部带一个以名称表达的必访点；正式数据还需扩展普通需求、排除条件和更多组合，不等于2000条正式训练集。
- 同名子串可能先匹配另一景点，已改为完全名称匹配优先、再按ID稳定排序，并加入测试。
- 3个高票价必访候选在本轮预算范围内未构成可行任务，丢弃并留记录；没有误标全局无解。
- 3072的GPU显存/吞吐、训练费用与学习效果均未实测。CPU无梯度forward不是训练；没有val/test模型成功率。

## 7. P2本地准备：验收通过，独立GPU smoke后由用户取消

以下为P2准备完成时的历史记录；本轮随后直接完成P3，不将P3冒充独立100条smoke。

1. 已实现受限CUDA smoke入口，默认只预检；起点必须为固定官方full_sft哈希、63,912,192参数全部可训练，数据只接受冻结100 train/20 val。3072完整长度、1epoch、batch4、accumulation1、LR1e-5、seed42；没有正式训练/Pretrain/RL/随机起点入口。
2. Linux CPython3.12/x86_64依赖单独跨平台解析，61包含PyTorch2.6.0/CUDA12.4，全部带SHA256；没有在Mac安装CUDA。Linux安装、实际驱动/GPU/BF16及训练显存仍待验证。
3. 已实现token加权验证与累积、AMP、确定性样本顺序、完整Python/NumPy/Torch CPU/CUDA RNG恢复；每5组/epoch末保存独立推理和FP32恢复状态，原子发布+SHA256、latest/best_trained分开，step0不当自训最佳。恢复指针发布中断的合成测试通过。
4. run同时保存配置、tokenizer、项目Git来源、上游revision、精确源码/依赖副本、逐步loss/LR/时间/token/显存/overflow/费用估算。费用输入必须来自实际小时价、批准上限、真实计费开始时间；停止计算不会停止平台计费，实际账单另存。
5. 已实现全部关键checkpoint的第二份版本化备份、Mac逐一SHA/strict-load、最新恢复模型完整性和val试跑入口。当前只以临时合成状态测试序列化/随机数/拷贝，**没有真实自训权重或CUDA连续/断点等价结果**。
6. 最终上传包`output/autodl/minimind-travel-p2-smoke.tar.gz`实测126,827,709 bytes（约121 MiB），57个输入文件，SHA256 `84a04c47fb26f7cfb2045af0f212c1287ae6d414ebfe403430bbaf9288059536`；打包代码commit `80f0f2e66da7b0d2539b312de314a4d07634a423`，当时工作区干净。只含官方baseline和train/val，没有test/oracle/凭据；不是课程源码ZIP。旧候选包与哈希记录保留，未覆盖。
7. `make p2-tests`实际20项通过；`make p2-verify`完整本地59项回归、47包依赖检查、compile、严格官方加载、120条独立mask通过。真实解包后用Python -S校验57文件，再在解包目录重新严格加载/检查120条，包内20项准备测试通过。
8. 第一次解包CPU预检因Mac执行沙箱的OpenMP共享内存限制退出（error179）；失败日志与当次59项通过记录保存在`results/p2_preparation/attempt01_sandbox/`。随后在正常本地权限下重跑同一离线验收通过，没有修改模型/数据/算法来绕过，也没有启动训练。

完整本地准备验收：`results/p2_preparation/acceptance.json`，状态明确为LOCAL_PREPARATION_PASS、p2_training_acceptance_complete=false；原P1的39项历史记录保留。`docs/AUTODL_SMOKE.md`保留独立smoke说明；本次实际操作见`docs/DIRECT_FORMAL_SFT.md`。

### 原下一步计划（已由用户后续指示替代）

先核对AutoDL实际卡型/显存/小时价和授权上限，再启动计费、上传/安装并做CUDA预检。真实训练日志、时间/显存/账单、全部关键版本/恢复状态回传、Mac严格加载与val试跑齐全后，才能标P2通过并决定P3规模。当前没有GPU吞吐、费用、loss或成功率结果，不直接运行上游默认pretrain入口。

### 远程依赖安装过程（历史，最终核验已通过）

当前远程准备补充：用户要求停止本地离线依赖包方案，已停止本机下载及先前远程wheel下载。正式代码/数据和官方baseline均已在实例；项目venv `/root/autodl-tmp/light-travel-env` 为Python3.12.3，核心torch/transformers/datasets/numpy/pyarrow/pandas/pydantic/jinja2/psutil仍未安装，36个wheel仅下载并校验，不能算安装完成。实际清单见results/p3_formal/current_remote_dependencies.json。学术加速按用户提供官方说明执行后，对GitHub/HuggingFace均connection refused；未用于PyPI，原依赖版本不变。训练未启动，models/travel目录不存在。

随后用户提供安装报错：清华源HTTPS read timeout。已确认pip check的绿色输出只针对当时已安装包，不能说明所需依赖齐全；升级项目pip24.0→26.3以支持断点重试，并将服务器缓存的36个包按原锁SHA256重新验证后成功安装。余下13包改为服务器端分段下载，未恢复本地依赖包方案，也未改训练依赖版本。所有安装阶段检查退出码，只有安装成功才继续pip check/版本与实际import/CUDA核验；仍未启动训练。诊断见results/p3_formal/install_error_diagnosis.json。

以上两个安装中间状态已由完整61包安装、实际import/CUDA前向与正式训练结果更新，失败记录仍保留。用户明确取消预算上限并跳过独立smoke，不影响固定起点、数据隔离和备份要求。

## 8. P3正式SFT、回传与Mac验证：技术验收通过（2026-12-05）

1. **数据冻结**：formal-v1为2000 train/200 val/200 test请求；test无SFT轨迹，未用于训练、选模或模型推理。1400/300/300 train分别为常规/修复/可证明无解；加入400条普通无必访需求和679条带排除需求。保护初始heldout，所有规定跨split重叠为0；8690真实工具事件重放、2200条mask/shift和逐字节重建通过。最长2781 tokens，实际采用3072，不截断。manifest SHA256为`3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05`。
2. **真实环境**：RTX4090 24564MiB、原生BF16，独立Python3.12.3 / torch2.6.0+cu124 / CUDA12.4，原Linux锁61包版本和哈希核验。缓存36包及同版本CUDA分发包先校验再复用，其余13包在服务器分段下载，未恢复Mac离线包方案。修复并发下载临时文件命名冲突后4项下载回归通过；总65项本地测试、22项云端准备测试和CUDA官方权重batch4×3072无梯度前向通过。
3. **实际训练**：formal-001从未修改的官方full_sft开始，2epochs、batch4、accumulation1、LR1e-5、seed42、BF16，共1000次有效更新；12,288,000计算token、9,719,168文本token、1,419,690监督token，overflow=0，无NaN/OOM。北京时间00:28:36至00:32:15，进程219.4805秒；CUDA分配峰值7,044,913,664 bytes。
4. **选模**：200条GPU val NLL依次为group0的0.694742、group1的0.475356、group500的0.023971、group1000的0.019217；按val选group1000，不读test。完整事件、1000行训练CSV、配置、精确代码和61包环境均归档。
5. **关键权重保全**：step0、step1、epoch1和epoch2共4个目录，各有推理权重、完整FP32恢复状态、配置/tokenizer和SHA256。云端独立`/root/autodl-fs/light-travel/formal-001-backup-v1`及Mac均核验全部80源文件。最终本地目录`models/travel/formal-001/`，最佳`checkpoints/group001000_epoch02_batch0000/weights.pth`为137,682,949 bytes，SHA256 `ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`。
6. **Mac真实验证**：全部4个推理和4个恢复模型strict-load通过；已更新版本的全部90个参数optimizer状态分别为step1/500/1000且有限。89个推理tensor键数值与官方起点不同。CPU FP32的200条val NLL=0.019188189340436947，验证114.7505秒；3条首工具调用探针均可解析。首调用及token loss不等于完整规划成功率；CUDA连续/断点训练等价仍未实测。
7. **费用与停机**：按用户单价1.88元/小时，训练进程时段折算0.1146元；首次成功SSH观察至训练结束约3.4853元，包含准备但不含更早开机、备份/回传，不能当总账单。实际租用开始和完整账单未知。全量回传后用户报告已关闭实例；Mac验证无需远程GPU，未重新连接或开机。

技术验收`results/p3_formal/acceptance.json`为PASS，范围是正式SFT、备份回传和Mac验证；不是完整项目或任务成功率验收。模型说明见`MODEL_CARD_FORMAL_001.md`，证据索引见`results/p3_formal/README.md`。训练代码包commit为`25e08bcaf224fa7f012de6e10e15c2034e1e0850`，新验证/分析代码单独提交，原P0/P1/P2历史证据不覆盖。

### 后续待外部核对

- Blackboard准确截止时刻、组号/组队登记和AI使用规则；PDF只给12月17日。
- 用户最终AutoDL账单；训练进程耗时不能替代整段租用费用。
- 最终权重/衍生数据发布位置及用户授权；当前未发布。

## 阶段总览

| 阶段 | 状态 | 证据/剩余门槛 |
|---|---|---|
| P0 | 完成，通过 | acceptance.json、SOURCE_AUDIT、真实原始探针 |
| P1 | 完成，通过 | 100 POI、三工具、独立验证、100 train/20 val/20 test，39测试及完整验收证据 |
| P2 | 本地准备通过；独立GPU smoke按用户要求跳过 | 保留原准备验收；不标为已完成GPU训练 |
| P3 | 技术验收PASS；最终账单待补 | 1000实际更新、4个完整版本、80文件哈希、全部推理/恢复加载、200条Mac val；acceptance.json |
| P4 | 未开始 | 锁定test、E0–E3对照、真实指标/失败分析 |
| P5 | 未开始 | 本地Planner/Arena/分析，实际工具事件与离线Demo |
| P6–P7 | 未开始 | 模型链接、报告/视频/ZIP、VeriGuide和课程提交核对 |
