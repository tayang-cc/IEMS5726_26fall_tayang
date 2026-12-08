# MiniMind-Travel

CUHK IERG4320 / IEMS5726A课程项目：通过官方MiniMind-3约64M Dense模型的领域SFT，构建Mac本地离线旅行规划助手。

源码仓库：[tayang-cc/IEMS5726_26fall_tayang](https://github.com/tayang-cc/IEMS5726_26fall_tayang)，默认分支`main`。仓库包含源码、前后端、依赖锁、文档、图表与实验记录，并保留原始实验提交历史。模型权重/恢复状态、原始下载数据、生成数据库/任务集、个人正式报告、视频和本地环境不包含在Git中；下载或重建步骤见下方文档。克隆代码本身不会提供自训模型，当前模型下载链接仍待补。

```bash
git clone https://github.com/tayang-cc/IEMS5726_26fall_tayang.git
cd IEMS5726_26fall_tayang
```

**正式SFT、Mac回载、独立评测和本地Web Demo已验收，正式报告正文已完成。** 官方MiniMind-3起点、2000条/2epochs/1000有效更新，4个推理/恢复版本完整保留。200条独立test上SFT可行任务49/170（28.8%）、正确无解拒绝23/30；官方基线在当前严格协议下均为0。E3仅将正确拒绝提高到26/30，无可行规划增益。Planner/Arena/Analytics、HTTP、现场模型、1440px桌面及390px手机检查通过；核心75项和请求解析5项测试通过。规划质量仍有明显局限。12页英文报告PDF/DOCX已在本地生成并逐页检查，VeriGuide回执待用户附上；模型发布、最终视频、课程源码包复现和提交仍未完成。远程实例已关闭，后续无需云卡。

当前工作区已准备好依赖和构建，可访问[本机Demo](http://127.0.0.1:8000)；重启用`make app`。首次安装/离线启动见[DEPLOYMENT](docs/DEPLOYMENT.md)。初始三景点示例经真实SFT及独立校验通过：故宫博物院→中国国家博物馆→颐和园，快照门票与估算交通共87.64元、13:44结束；这不是平均准确率承诺。

## 项目约束

仅从官方full_sft_768.pth做全参数SFT；不预训练、不训练tokenizer、不做任何RL。Mac用于开发/CPU或MPS推理；后续训练仅在获授权的AutoDL。首版北京单人一日、2–4景点，约100个POI；门票与离线交通估算，不含餐饮/酒店；数据快照与示意路线不代表实时信息。

## 文档与证据

- [来源、许可证、实际数据和兼容性](docs/SOURCE_AUDIT.md)
- [阶段进度与验收](docs/PROGRESS.md)
- [实施计划、目录结构与阶段门槛](docs/IMPLEMENTATION_PLAN.md)
- [第三方归属](THIRD_PARTY_NOTICES.md)
- [P1数据卡、单位、切分、token长度和复现](docs/DATA_CARD.md)
- [数据EDA：来源、清洗、真实字段转换、合成与监督表示（7组图）](docs/DATA_EDA.md)
- [AutoDL smoke上传、训练、恢复及Mac回传说明](docs/AUTODL_SMOKE.md)
- [用户最新指定的直接正式SFT及真实环境记录](docs/DIRECT_FORMAL_SFT.md)
- [本轮模型卡、权重哈希与加载](docs/MODEL_CARD_FORMAL_001.md)
- [完整任务评测协议与实际结果](docs/EVALUATION.md)
- [Mac本地应用安装与运行](docs/DEPLOYMENT.md)
- [自行录制视频：启动预检、成功/失败案例、录屏与MP4导出](docs/RECORDING_GUIDE.md)
- [8分30秒录制流程与英文讲解稿](docs/DEMO_SCRIPT.md)
- [正式报告位置、复现命令和验收范围](docs/REPORT_BUILD.md)
- `results/p0/`：固定来源元信息、逐文件哈希、字段/行数、CPU/MPS原始输出、协议/mask/shift检查、验收记录。
- `results/p1/`：可重建SQLite/数据清单、498个工具事件重放、120条mask/长度检查、39项测试与验收。
- `results/p2_preparation/`：59项当前回归、包内20项准备测试、120条mask/strict-load预检、57文件上传清单/解包校验；CUDA和真实训练验收明确未完成。
- `results/p3_formal/`：正式2000/200/200数据、65项本地/22项云端准备测试、完整训练日志/CSV、Mac验证、4个恢复状态检查与acceptance.json；这是尚未做test时的历史P3记录。
- `results/p4_test/test-001/`：冻结身份、800条真实E0–E3记录、2780工具事件重放、metrics/CSV、失败分析与PNG/SVG/PDF图表；P3之后实际执行的独立test。
- `results/p5_app/`：构建/HTTP/真实模型/离线连接阻断检查、桌面/手机截图；此前失败也保留。
- `results/data_eda/eda-001/`：冻结数据的7张统计表、原生表示样本、7组PNG/SVG图、输入/代码哈希及重建/测试/页面验收。
- `results/recording_readiness/recording-001/`：2026-12-08录制准备检查、真实Live成功/失败/对比、浏览器预演和系统MP4导出测试；不是最终演示视频。
- `results/report/report-001/`：正式报告的图表、输入/输出哈希、分母核对、原生脚注与12页版式检查；本地PDF/DOCX在`output/report/report-001/`，个人封面信息不纳入Git。

根目录PROJECT_SPEC.md与课程PDF是需求原件，保持不变。

## Mac安装与复现

本机已建立`.venv`，Python3.12.16、torch2.6.0、transformers4.57.6、datasets3.6.0、pydantic2.11.5（共47包）；完整依赖锁在requirements-mac.lock。P0原43包锁文件保留在results/p0。需要重新安装时，下面是命令示例（先确认当前目录是项目根目录；已存在环境无需重建）：

```bash
UV_CACHE_DIR="$PWD/.cache/uv" uv venv --python 3.12 .venv
UV_CACHE_DIR="$PWD/.cache/uv" uv pip sync --python .venv/bin/python requirements-mac.lock
make download
make p0-verify
make p1-data
make p1-verify
```

download只下载固定HF revision的官方SFT权重和审计小数据；不会下载Agent-STAR权重或305MB航班表，也不会训练或访问付费服务。源数据/模型分别存data/raw和models，默认忽略Git。MiniMind核心代码和tokenizer已vendor，首次推理不需再克隆GitHub。

当前已下载模型和数据，可直接离线执行：

```bash
make smoke-cpu RUN_ID=local-check-01
make protocol-check RUN_ID=local-check-01
```

每次更换RUN_ID保留旧记录。CPU/MPS探针输出完整prompt、原始生成token、真实工具请求、时延和采样内存。可选依次运行make smoke-mps-fp32和make smoke-mps-fp16，避免同时运行影响测速；默认CPU FP32在当前短提示上更快。

本地推理脚本强制离线，只读取模型文件；工具探针只解析请求，不实际执行旅行规划。protocol-check对一个真实字段的序列化fixture检查原生loader、标签和实际无梯度forward的shift，不反向传播或保存训练权重。make compile只检查Python语法。

P0采集工具`collect_hf_metadata.py`是审计发现工具，默认拒绝覆盖已有元信息；需要重新审计应指定新的--output目录，不能悄悄移动已锁定revision。make p0-verify检查原P0资产/证据并更新验收时间，不重新生成模型效果。

## P1工具和数据验收

```bash
make p1-data
make p1-verify
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
make demo-tools KIND=infeasible RUN_ID=my-demo
```

以上expert demo真实执行共享工具，并标注为离线专家，不能当作模型规划效果。金额均为人民币分；交通为情境估算，价格为固定快照，零价未实时核实。模型/专家决定ID，工具不替换路线；原始预算/时段不可由模型放宽。search增加可选名称query，仍是三工具。

P1样本只在native_sft/train.jsonl和val.jsonl中存原生conversations；task_id/split等另存metadata，test没有SFT轨迹。固定预处理不改官方tokenizer/template。P1完整轨迹最大2761 tokens，选择max_seq_len3072，不能用768/1024静默截断。数据卡保留“都有必访名称”等smoke局限；正式formal-v1已扩展至2000/200/200、最长2781，并加入普通与排除需求，训练与test保持隔离。

## P2本地准备与下一步

```bash
make p2-preflight   # 默认只预检，不训练
make p2-tests       # 20项准备测试，checkpoint仅为临时合成状态
make p2-verify      # 验收已经存在的上传包，含59项本地回归和真实解包检查
```

上传包在`output/autodl/minimind-travel-p2-smoke.tar.gz`，126,827,709 bytes，SHA256和57个实际文件清单见`results/p2_preparation/transfer_receipt.json`。含官方baseline和train/val；不含test/oracle。此tar不是课程源码ZIP。`make p2-bundle`用于首次打包，已有包会拒绝覆盖；代码变更后用新的P2_BUNDLE/P2_RECEIPT名称保存并验收。

受限训练入口、完整状态恢复、不可覆盖checkpoint、备份/Mac回载与val探针已实现；P2准备配置为`source_code/configs/sft_smoke.json`，候选历史文件保留。默认禁止Mac/CPU/MPS训练；smoke模式受限为100条，正式模式另有冻结2000条的显式配置。后续正式GPU实测见下节；CUDA连续/断点更新等价仍未实测。

用户后续已明确要求跳过独立100条smoke、不设预算上限，已按DIRECT_FORMAL_SFT.md检查后完成正式SFT。P2独立GPU smoke保留为未执行，不将它标通过。

## 已训练模型与Mac复验

完整模型目录为`models/travel/formal-001/`，保留step0、step1、epoch1、epoch2的推理和FP32恢复权重，配置/tokenizer、optimizer/scaler/RNG、精确源码、环境、stdout与事件日志。最佳推理文件为`checkpoints/group001000_epoch02_batch0000/weights.pth`，137,682,949 bytes，SHA256 `ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`。所有权重忽略Git。

```bash
make p3-summary
make p3-checkpoints
make p3-val RUN_ID=formal-local-check-02
make p3-verify RUN_ID=formal-local-check-02
```

这些命令只做本地分析、加载及推理，不训练；使用新RUN_ID保留旧验证结果。真实GPU val NLL从0.694742降至0.019217；回传权重在Mac CPU FP32上的NLL为0.019188，3条首调用探针均可解析。不能用这些数字代替任务成功率；实际P4结果49/170见EVALUATION。全部80文件哈希、4个推理和4个恢复模型加载、所有90个参数的optimizer状态检查通过，官方base未改动。

训练进程耗时219.48秒，按用户提供的1.88元/小时折算该进程时段约0.1146元；从首次SSH观察到训练结束约3.4853元，包含准备且不含后续回传与更早开机时间，最终账单待补。P4独立对照与P5 Demo现已完成，后续为P6/P7模型链接、完整报告/视频与课程交付；报告/录制提纲已保存。未授权模型/数据发布或远端推送。

课程代码包保留source_code/与application/；训练模型和视频以外部链接/单独提交，不放ZIP。正式课程截止日期为2026-12-17，具体时刻和提交入口需在Blackboard核对。
