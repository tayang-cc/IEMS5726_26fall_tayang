# 项目进度

最后更新：2026-12-08（Asia/Shanghai）。**P0、P1、P3技术验收、P4完整独立评测和P5本地运行/交互验收通过；P2独立GPU smoke按用户要求跳过。数据EDA、录制技术材料和12页英文正式报告正文已完成，源码已按用户要求上传指定GitHub仓库。** 报告含10幅图/截图、10张表、4个已解决挑战、真实失败及局限、原生脚注与参考文献；封面按用户信息填写且不写组号，VeriGuide回执由用户稍后提供。896个历史test文件和原冻结75份源码/配置哈希保持，未重新推理、训练或开GPU。SFT可行成功仍49/170。最终视频、模型下载链接、课程源码包/干净解压复现和课程提交仍未完成，完整云账单待补。第1–7节是历史记录，最新见第8–15节。

## 当前约束

- 官方MiniMind-3 Dense full_sft为唯一训练起点，仅全参数领域SFT。
- 没有Pretrain、tokenizer训练、任何RL或奖励模型；用户已自行启动AutoDL并授权正式SFT，不设预算上限，单价1.88元/小时；已完成2000条/2epoch全参数SFT。用户于2026-12-08授权指定仓库的源码上传，模型权重尚未发布。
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

## 9. P4独立完整任务评测：完成，技术验收PASS

- 冻结代码commit `a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c`，冻结时clean；身份SHA256 `ab22b954dcd424375eac994bd4a0543a3e8d842a35784a928df92f42786894fd`。75个源码/config/锁文件副本、数据与模型身份均保存。先开发val6，再冻结全部test200，不用test调参；未追加训练。
- Mac CPU FP32、greedy、4 threads、相同system/schema/controller，最多5工具/6生成/1536新tokens，200条中170可行/30有证明无解。全部模式各200条，共800真实记录；test oracle仅在生成完成后计分。
- E0离线专家170/170可行、30/30拒绝；不是模型成绩。E1官方0/170、0/30；仅代表本轮严格协议。E2自训49/170（28.8%）、23/30（76.7%），全部正确72/200（36.0%）。E3复用E2、仅整理已观察到工具证明，49/170、26/30，全部75/200；3次系统整理均改善拒绝，无可行规划增益。
- E1工具JSON有效292/311，typed参数81/311；E2分别1010/1020和940/1020。E1平均/P95任务时延3.2296/7.1905秒，E2为7.8411/9.3680秒，均不含加载/预热；E2多步调用更长，不据此声称模型每token更慢。
- 自训可行任务按2/3/4点分别22/68、15/56、12/46。112/200任务曾发生VISIT_COUNT、28 TIME_EXCEEDED、23 OPEN_HOURS、23 BUDGET_EXCEEDED、3 MISSING_REQUIRED，非互斥发生率；保存真实失败样本。低val NLL不能替代规划成功率。
- 全部2780工具事件按原始生成参数重放一致，800终答重新独立评估；400个模型初始prompt无隐藏具体ID/参考答案。SQLite实际文件SHA256自P1未变，官方/SFT权重哈希未变，E3无新增推理或工具。技术PASS是记录完整性，不是准确率门槛。

证据：`results/p4_test/test-001/acceptance.json`、`metrics.json`、`per_task.jsonl`、`failure_analysis.json`、`checksums.json`及真实PNG/SVG/PDF图表。协议和复现命令见EVALUATION.md。

## 10. P5本地Web Demo：完成，HTTP与浏览器验收PASS

- 已实现FastAPI + Vue/Vite/TypeScript：Planner、同输入Live Compare/明确标注的Replay Arena、Dataset/Training Analytics。共用冻结模型、三工具、SQLite和validator；Live不调用solver或读取test oracle。原始用户字段经确认后生成中文请求，模型实际决定ID/顺序。
- 原47包推理环境未改；独立`.venv-app`55包，全部47包版本相同；独立`.venv-analysis`11包。Node23.11.0、Vue3.5.47、Vite8.4.1、TypeScript5.9.3，完整哈希/安装锁保存。5个请求解析测试通过，vue-tsc及生产构建通过。
- HTTP实际核验health、100 POI/真实split统计、解析歧义、200条Replay/图表、非法输入422、同时推理409和真正官方/SFT顺序推理。首次FastAPI原生遥测接口不兼容导致500，查实际源码后显式关闭未使用的原生遥测，业务metrics保留；失败记录不覆盖。
- 两景点现场案例因VISIT_COUNT失败并保留；三景点文化、300元、09:00–18:00现场案例真实成功：故宫博物院→中国国家博物馆→颐和园，门票30元+估算交通57.64元，总87.64元，13:44结束，独立验证通过。此例成为Demo初始输入，不代表平均准确率；早先沟通中第三站误写为天坛，实际数据和页面已明确为颐和园。
- 浏览器连接器两次超时后，用隔离临时profile的本机Chrome158实际点击、推理、回放、分析并保存截图。1440px桌面与390px手机通过，无横向溢出、页面JS异常、HTTP错误或意外外部页面请求；地图标签经实际截图检查改为错开放置。未使用静态假工具轨迹。
- 在Python外部连接被阻断的验收服务中，完整HTTP/现场模型及浏览器流程仍通过；唯一被拒连接是刻意控制探针，不是模型请求。此证明范围为应用Python进程及观察到的页面请求，不声称OS全局断网审计。

证据：`results/p5_app/acceptance.json`、`http-003/acceptance.json`、`browser-002/acceptance.json`及四张实际截图。原模型4个推理/恢复版本继续完整保留；未重开AutoDL、追加训练或发布。服务绑定localhost8000，运行/重启说明见DEPLOYMENT.md；P6/P7提纲为report_outline.md与DEMO_SCRIPT.md，尚不是成品报告/视频。

## 11. 课程交付与数据科学证据审计（2026-12-05）

用户明确强调数据科学评分的重要性。重新核对课程13页PDF、PROJECT_SPEC、实际代码与产物后，数据收集/预处理/表示15、建模15、可视化15合计45分。现有来源/清洗/表示/SFT/独立test证据真实且充分可用，下一步优先补EDA、token/预算/工具分布、分层失败分析与报告表达。

P5既有PASS是运行、HTTP、现场模型与桌面/手机交互的技术验收；本次更细核对发现预算、任务复杂度、token与工具调用分布等尚未形成完整图表展示，不能把原技术验收当作所有规范细项或课程提交都完成。历史acceptance与冻结模型/test不改写。

正式报告目前只有提纲，视频只有脚本/截图，自训模型没有外部下载链接，课程源码ZIP/RAR、干净解压复现、真实签名VeriGuide回执与Blackboard提交均未完成。完整逐项矩阵、证据路径、45分主线优先任务及需要用户的信息见[SUBMISSION_AUDIT.md](SUBMISSION_AUDIT.md)。本次未增加训练或重开GPU。

## 12. 数据EDA与表示：完成（2026-12-05）

按用户指定的“怎么来、做了哪些处理、可视化”补充 [DATA_EDA.md](DATA_EDA.md)，对应 `results/data_eda/eda-001/`。本次不修改冻结数据、不加载模型做EDA、不训练；浏览器另运行一次已有SFT的本地Demo回归，没有重跑独立test。

1. 分开标注公开ChinaTravel景点快照、规则合成需求、离线专家/真实工具响应、估算交通；补固定revision/CC BY 4.0/归属、原始10字段与哈希。
2. 335行选择决定重新对账：88范围外、65类别外、82合格未选、100选中；335→247→182→100。原始无空白/无效/重复ID/重复名称，不虚构删脏行、填充或去重。
3. 展示颐和园源CSV第6行到稳定ID/分币/分钟/类别/来源元数据的真实转换，类别候选137/32/13到55/32/13的选择偏差，以及68源零价、100未知更新时间/CRS的现实局限。
4. 导出2400条公开任务特征、2200条token统计、8690条专家工具交换与3072位置的真实样本mask；test Native SFT=0，不读取test oracle。660次负响应是修复/无解教学数据，不写成模型错误率。
5. 7组图保存PNG/SVG：来源流水线、清洗决定、POI概况、请求分布、token监督分解、专家工具轨迹、单条原生角色/监督掩码。分析页新增3个数据视图并提供SVG下载。
6. 17个输入哈希、原P4冻结75文件均保持；新增EDA代码另存来源哈希。旧runner仍要求当时源码集合，复现历史test使用固定commit/精确副本，没有修改冻结验收来容纳新代码。
7. 新目录重新采集/绘图，12份数据/表示产物+14个图文件全部逐字节一致；85项核心/新增EDA/请求测试通过。真实API9个成功端点、未知图404；Chrome1440px桌面/390px手机点击全部视图、图加载及已有模型演示通过，页面无JS异常/HTTP错误/外部请求。

验收索引：`results/data_eda/eda-001/acceptance.json`、`checks/`与最终 `results/p5_app/browser-004/`（初次EDA检查browser-003也保留）。本地应用仍用 `make app`；当前服务已更新。原P3/P4/P5验收与关键权重继续保留，GPU无需重启。

## 13. 自行录制视频的准备检查：技术材料就绪（2026-12-08）

1. 原本地服务已停止，本轮重新启动于127.0.0.1:8000；实际venv Python3.12.16/55包依赖检查通过。两推理权重、SQLite、dataset与原冻结75份源码/配置哈希保持，没有重开GPU或训练。
2. 新增 [RECORDING_GUIDE.md](RECORDING_GUIDE.md) 和扩展 [DEMO_SCRIPT.md](DEMO_SCRIPT.md)：每页点击、真实字段/结果、Live/Replay区分、数据EDA、训练/评测讲解、四个挑战、计划8分30秒流程、录屏/声音/MP4与最终自检。
3. 实际HTTP/浏览器预演：3点文化请求有效，故宫→国博→颐和园、87.64元、13:44；2点真实失败，工具内层VISIT_COUNT，最终CALL_LIMIT/INVALID_FINAL_JSON；同输入官方失败/SFT有效。没有把预演个案当新的独立test，原成绩不改。
4. 原有全部页面和7图在browser-005桌面/手机验收通过；另实际点击2点失败并展开具体错误，再恢复3点进行Live Compare，保存新截图。无页面JS异常/意外外部请求。
5. 新增 `make recording-check`，只读检查本地资产/哈希/19个HTTP请求，不推理、不录像；状态明确TECHNICAL_READY，组号/麦克风权限/实际成片仍列手动未验证。2个预检负例测试与5个既有请求测试通过。
6. 系统自带avconvert的MOV→MP4在合成2秒色块/音调样本上通过，mp42容器、1视频+1音频轨、原MOV保留；没有捕获用户屏幕/麦克风，也不把合成样本当项目视频。

证据：`results/recording_readiness/recording-001/` 和 `results/p5_app/browser-005/`。当前可以自行录制，但**尚无最终演示MP4，声音/权限和组号仍需用户确认**。报告、模型链接、课程源码ZIP及真实VeriGuide等提交项仍待完成，与“录制技术材料齐备”分开。

## 14. 正式报告正文与数据/失败分析：完成（2026-12-08）

1. 完成12页英文正式报告PDF及可编辑DOCX，保存于本机`output/report/report-001/`。按用户提供的真实姓名/学号填写封面，不写组号；用户确认无额外工具披露规定，真实VeriGuide回执稍后由用户提供。没有制作签名/回执或对外提交。
2. 重点串起来源、335→247→182→100筛选、真实单位转换、配额偏差、零价/未知元数据、合成请求/组隔离、专家轨迹、native JSONL/token/mask、SFT配置/选模与独立任务评估。8组可复现论文图和2张原始UI截图共10幅图，另含10张表；4个已解决工程挑战与未解决规划局限分开说明。
3. 从200条已保存E2轨迹核清分母：VISIT_COUNT在全部200任务出现112次任务级发生，最终128失败任务中出现98次，另14次属于最终正确无解拒绝。原`failure_analysis.json`的98对应失败子集；不覆盖旧记录。所有非互斥违规与最终互斥失败数分开解释。
4. 896个原test产物、原冻结75份源码/配置、官方/自训权重和原文档哈希核验通过。新增`source_code/reporting/`为事后采集/绘图/排版/核验模块，不改变冻结运行身份；没有读取test oracle、重新生成模型输出或调整实验。
5. PDF及DOCX文本、脚注、元数据和包内XML的术语/占位文本扫描通过；7个原生脚注引用与定义匹配，10个嵌入图像逐字节对应已核验原图。最终导出12页逐页查看，无缺字、裁掉标签、表格溢出或孤立续页；界面截图使用原图的原生裁切。
6. 验收与图表保存`results/report/report-001/`，构建说明见[REPORT_BUILD.md](REPORT_BUILD.md)。含个人封面的交付文件和身份JSON仅留本地、忽略Git；源码/配置/核验记录保留。正文完成不等于包含签名回执的最终提交包完成。

## 15. 指定GitHub仓库上传：完成（2026-12-08）

1. 按用户明确指示上传到公开仓库[tayang-cc/IEMS5726_26fall_tayang](https://github.com/tayang-cc/IEMS5726_26fall_tayang)，默认分支`main`。初始远程为空，连接器确认push权限；未改变仓库可见性或覆盖已有远程历史。
2. 上传前扫描当前分支全部11个提交、1293个历史blob（53,177,892 bytes）及1397个已跟踪文件。两处规则匹配经源码核对为localhost拒绝测试和上游`args.api_key`变量引用，没有检测到真实凭据；未跟踪权重、恢复状态、个人报告、身份JSON、环境/缓存或视频。
3. 通过Git保留完整既有提交历史，包括冻结评测commit。首次HTTP 400后确认远程仍为空，以本次命令的HTTP/1.1及100MiB postBuffer重试成功；没有改全局Git配置或强推。首次上传commit为`aaca6fa05d3cbedda5e63c2bfe154ec74abaab4e`，远程SHA与本地相同，GitHub连接器读回README且blob一致。
4. README补充仓库地址、克隆命令和资产边界；上传前核查证据在`results/repository/github-001/preflight.json`，本机传输/最终SHA记录在`results/local/github-upload-001/`。代码上传不等于发布自训模型、上传个人报告/视频、完成课程ZIP干净复现或代提交课程；本地模型和报告继续保留。

## 阶段总览

| 阶段 | 状态 | 证据/剩余门槛 |
|---|---|---|
| P0 | 完成，通过 | acceptance.json、SOURCE_AUDIT、真实原始探针 |
| P1 | 完成，通过 | 100 POI、三工具、独立验证、100 train/20 val/20 test，39测试及完整验收证据 |
| P2 | 本地准备通过；独立GPU smoke按用户要求跳过 | 保留原准备验收；不标为已完成GPU训练 |
| P3 | 技术验收PASS；最终账单待补 | 1000实际更新、4个完整版本、80文件哈希、全部推理/恢复加载、200条Mac val；acceptance.json |
| P4 | 完成，技术验收PASS | 200任务×4模式、800记录、2780事件重放、真实指标/失败分析/图表；质量局限明确 |
| P5 | 运行/交互技术PASS；数据EDA展示已补齐 | Planner/Arena/Analytics、7组数据/表示图、重建/桌面/手机验收通过；报告失败分层图和数据解释已补齐 |
| P6–P7 | 录制材料/讲稿及正式报告正文就绪，完整交付未完成 | 报告12页PDF/DOCX已核验，待用户提供真实VeriGuide；另需最终视频、模型链接、课程ZIP/干净复现和课程提交 |
