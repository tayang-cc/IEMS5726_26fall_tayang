# 运行与实验账本

记录规则：只有实际执行才写完成；每条记录链接原始输出、配置、输入/权重哈希。训练/val/test分开，P0探针不计作旅行评估，不用未来结果补写历史。

## 已执行：P0兼容性探针（2026-12-04）

共同起点：官方full_sft_768.pth，SHA256 `5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0`；source commit `96de8920ad12d888fb5c1c8ab4a42065f4c2ed98`；环境见results/p0/environment.json与requirements-mac.lock。greedy、seed42、4 threads、KV cache、关闭open_thinking，8-token warmup。

| 运行 | 实际命令（项目根目录） | 原始证据 |
|---|---|---|
| P0 CPU FP32 | `.venv/bin/python source_code/scripts/smoke_inference.py --device cpu --dtype float32 --output results/p0/inference_cpu_fp32.json` | 相应JSON内含完整prompt/token IDs/输出/计时/内存 |
| P0 MPS FP32 | `.venv/bin/python source_code/scripts/smoke_inference.py --device mps --dtype float32 --output results/p0/inference_mps_fp32.json` | 相应JSON |
| P0 MPS FP16 | `.venv/bin/python source_code/scripts/smoke_inference.py --device mps --dtype float16 --output results/p0/inference_mps_fp16.json` | 相应JSON |
| P0 native协议 | `.venv/bin/python source_code/scripts/check_native_protocol.py`（首次运行时默认输出results/p0；当前CLI改为显式--output-dir以保留旧记录） | results/p0/native_tool_fixture.jsonl、render文本、native_protocol_check.json |
| trainer接口 | `.venv/bin/python source_code/vendor/minimind/trainer/train_full_sft.py --help` | results/p0/train_full_sft_help.txt；没有启动训练 |

每配置仅两个短探针；三个设备/精度均strict-load和解析成功。当前CPU短探针更快，完整任务性能尚未评估。native前向loss仅用于验证shift，不是训练/验证指标。详见SOURCE_AUDIT.md。

## 尚未执行

独立P2 GPU smoke按用户明确指示跳过，CUDA连续/断点更新等价、可选E4/E5、额外训练和最终账单核对尚未执行。P3正式SFT、P4独立test和P5应用的实际记录见下文；早期阶段保留当时状态。

## 已执行：P1数据/环境验收（2026-12-04）

数据/环境版本beijing-100-v1与smoke-tools-v1，seed42；原始源和vendor不变。新增Pydantic2.11.5（总47包），P0原依赖锁另存results/p0，当前精确版本见requirements-mac.lock。

实际执行：`.venv/bin/python -m source_code.data_pipeline.build_snapshot`、`.venv/bin/python -m source_code.data_pipeline.generate_smoke --output data/splits/smoke-v1`、`.venv/bin/python -m source_code.scripts.verify_p1`；统一入口为`make p1-data`和`make p1-verify`。CLI专家演示已分别用KIND=regular、repair、infeasible和RUN_ID=p1-fresh-demo执行。

产物：100 POI、9900估算交通边；train100/val20/test20（test无SFT）；39测试通过，数据/库逐字节重建，498工具事件重放一致，120条独立mask检查，无关键截断/跨split重叠。17条test参考计划与3条无解证书只作数据一致性检查，没有LLM test推理。

Token长度实际需要3072：train最大2761，P50/P95/P99为2456/2694.35/2725.36；每epoch固定长度计算307200 tokens。最长样本官方权重无梯度forward/独立CE相等0.621837139，**只用于shift兼容性，不能列入训练/val效果表**。本机没有backward或optimizer更新。

完整记录results/p1/，数据卡说明全部限定条件。后续P2仍需CUDA包装/版本化备份、用户租卡授权与真实吞吐/费用；候选batch4/1epoch/LR1e-5配置不代表已训练。

## 已执行：P2本地准备验收（2026-12-04，非训练）

官方起点和P1冻结manifest均未变；运行配置`source_code/configs/sft_smoke.json`只被读取/预检，未执行SFT。Linux锁跨平台解析目标CPython3.12/x86_64、torch2.6.0/CUDA12.4，共61个带哈希依赖；Mac仍为47包。

| 实际执行 | 证据与范围 |
|---|---|
| `uv pip compile requirements-linux.in --python-version 3.12 --python-platform x86_64-unknown-linux-gnu --generate-hashes --no-build -o requirements-linux.lock`（UV_CACHE_DIR为本项目.cache/uv） | 独立Linux锁；只解析/下载元信息，没有在Mac安装CUDA |
| `.venv/bin/python -m source_code.training.train_sft --output results/p2_preparation/preflight_initial.json` | 早期严格官方加载/100 train+20 val预检，训练false；最终源码检查见当前preflight.json |
| `make p2-tests` | 修复指针发布中断后20项准备测试通过；临时checkpoint与optimizer状态均为合成序列化fixture，没有反向或参数更新 |
| `make p2-bundle` | 首个候选随后归档到output/autodl/candidates，最终包126,827,709 bytes、57文件；实际SHA256与清单见transfer_receipt.json |
| `make p2-verify` | 59本地回归、47包依赖一致、compile、严格官方加载/120条mask；真实解包，Python -S校验57文件，解包目录再次预检及20项准备测试通过 |

最终上传包项目commit为`80f0f2e66da7b0d2539b312de314a4d07634a423`（当时clean），上游commit不变；SHA256 `84a04c47fb26f7cfb2045af0f212c1287ae6d414ebfe403430bbaf9288059536`。打包和验证的是官方起点文件，不是自训模型。原P0/P1结果不覆盖，当前回归独立保存。

首次完整验收的59项回归和标准库解包校验已通过，但解包CPU预检受Mac执行沙箱OpenMP共享内存限制（error179）退出；原始日志保存在attempt01_sandbox。随后在正常本地权限下执行同一离线命令通过，最终验收时间22:15:46 Asia/Shanghai，见acceptance.json。未关闭模型确定性、修改数据或启动训练。

本次本地预检仅统计真实数据：train文本245,890 tokens、shift后监督36,738、固定计算307,200/epoch；val文本49,582、监督7,388、固定计算61,440/轮。这些是数据算量，不是GPU吞吐或模型指标。全部GPU安装/前向/反向、连续和断点训练等价、训练loss/显存/费用、真实权重备份回传和Mac val仍未执行；没有任何自训效果结论。

## 已执行：formal-001正式SFT（2026-12-05，北京时间）

用户已启动实例并授权正式SFT，明确不设预算上限、跳过独立smoke。原规范的smoke/人工上限要求只对本轮被此指示替代，官方起点、架构、仅SFT、任务范围和备份要求未改变。

训练包commit `25e08bcaf224fa7f012de6e10e15c2034e1e0850`（打包时clean），官方起点及上游revision同P0，未修改vendor。正式formal-v1为2000/200/200，训练只读train/val；manifest SHA256 `3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05`。8690事件重放、2200 mask/shift、无重叠与逐字节再生成均通过；测试没有SFT轨迹或LLM推理。

真实AutoDL为RTX4090 24564MiB、BF16可用，基础镜像实际torch2.5.1，与截图不同。独立venv最终使用Python3.12.3/torch2.6.0+cu124/CUDA12.4、原锁61包。网络超时和pip中间不完整状态分别记录；服务器复用已核验36包及同版本CUDA分发包、分段下载剩余13包后，完整版本/import、22准备测试和CUDA无梯度前向通过。分段下载临时命名冲突已修复且4项合成字节回归通过，总本地65测试通过。未恢复Mac离线依赖下载，没有在Mac安装CUDA。

实际入口由`source_code/scripts/run_recorded_sft.py`启动`source_code.training.train_sft --config source_code/configs/sft_formal_v1.json --execute`，完整argv和进程退出码见process_record.json，精确配置见train_config.json。开始2026-12-04T16:28:36.245670Z、结束16:32:15.726171Z（北京时间12月5日00:28:36–00:32:15），退出0，219.4805秒。

| 实测项 | 结果 |
|---|---:|
| train / val、epochs | 2000 / 200、2 |
| batch / accumulation / seq_len | 4 / 1 / 3072 |
| LR / seed / precision | 1e-5 / 42 / native BF16，FP32参数 |
| 有效optimizer更新 / overflow跳过 | 1000 / 0 |
| 计算 / 非padding文本 / 监督tokens | 12,288,000 / 9,719,168 / 1,419,690 |
| 首 / 末minibatch训练loss | 0.7162213922 / 0.0058299890 |
| 前 / 后50组监督token加权loss | 0.1289154433 / 0.0096941904 |
| GPU val NLL：group0 / 1 / 500 / 1000 | 0.694742 / 0.475356 / 0.023971 / 0.019217 |
| 单步计算均值 / P95秒 | 0.1242985 / 0.1305853 |
| CUDA分配 / 保留峰值bytes | 7,044,913,664 / 7,392,460,800 |

按val选group1000，不使用test调参。单步计时不包含初始化/验证/保存，训练进程耗时也不等于总租卡时间。用户单价1.88元/小时；训练进程时段估算0.1146176元，从首次SSH观察至训练结束估算3.4852892元，后者含准备、不含更早开机与后续备份/回传。完整账单未知，不把任何部分时段称为总费用。

保存group0、1、500、1000共4个推理/FP32恢复版本；独立文件存储`/root/autodl-fs/light-travel/formal-001-backup-v1`核验80文件后，全量回传Mac。最终目录`models/travel/formal-001/`，最佳权重SHA256 `ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`；全部配置、tokenizer、optimizer/scaler/RNG、运行源码、环境、stdout和逐步事件保留。用户确认关闭GPU；未再连接或启动远程实例。

## 已执行：formal-001 Mac复验与恢复检查（2026-12-05）

实际命令：

```bash
.venv/bin/python -m source_code.scripts.summarize_sft --cloud-summary results/p3_formal/cloud_summary.json --events results/p3_formal/events.jsonl --output results/p3_formal
.venv/bin/python -m source_code.training.evaluate_returned --directory models/travel/formal-001 --output results/p3_formal/mac_validation.json --probes 3
.venv/bin/python -m source_code.scripts.verify_formal_run --directory models/travel/formal-001 --validation results/p3_formal/mac_validation.json --metrics results/p3_formal/training_metrics.json --output results/p3_formal/acceptance.json
```

Mac CPU FP32，200条相同val masked-token NLL=0.019188189340436947，114.7505秒；3条greedy首调用均产生可解析search_attractions请求，query为钟鼓楼、祈年殿、北京艺术博物馆。完整prompt/原始token/text均保存，输入只含system/user/schema，没有专家assistant答案。它们不是完整多轮规划评估，不能写“成功率100%”。

全部80源备份文件SHA256通过；4个推理和4个恢复模型均strict-load。3个更新版本的optimizer状态覆盖全部90个唯一参数张量，step为1/500/1000且moments有限；89个推理state-dict键与官方数值不同，官方base哈希不变。CUDA连续/断点更新等价尚未实测。`acceptance.json`技术PASS仅覆盖正式训练、权重保全及Mac验证，真实完整任务效果留给P4。

原始证据索引：`results/p3_formal/README.md`；训练曲线数据`events.jsonl`、`training_steps.csv`；模型说明`docs/MODEL_CARD_FORMAL_001.md`。模型和恢复文件忽略Git，不放课程ZIP。

## 已执行：test-001独立完整任务比较（2026-12-05）

先运行6条开发val（E2为3/6），随后冻结commit `a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c`、
身份`ab22b954dcd424375eac994bd4a0543a3e8d842a35784a928df92f42786894fd`。
真实命令为`make p4-freeze`、`source_code.evaluation.runner run`、`make p4-summary`和
`make p4-plots`，stdout/stderr、75源码副本、全部800条真实记录均保存。
测试后未修改模型、system/controller或限制再重跑；无新增训练或云GPU使用。

170可行/30无解任务：E0专家170/170、30/30；E1官方0/170、0/30；E2自训49/170、
23/30（全任务72/200）；E3系统终答整理49/170、26/30（75/200）。E3无额外生成/工具/
solver，只改善3次拒绝的终止结果。具体分母、JSON/参数指标、时延和分层见EVALUATION。
E2平均/中位/P95为7.8411/8.4150/9.3680秒；加载和预热不计。

Posthoc独立重放2780工具事件、核验800终答、400初始prompt无具体隐藏ID/参考答案；
75份源码、实际SQLite文件及两权重哈希均匹配。`verify_artifacts.py`和acceptance.json
保存验证方法与PASS。失败分析显示112/200曾有景点数量违规，不能把val低loss当成
端到端成功。原始曲线和PNG/SVG/PDF图形均从实际记录生成，不编造误差条。

## 已执行：P5本地应用与离线验收（2026-12-05）

FastAPI/Vue/Vite/TypeScript应用真实构建并运行于localhost8000；Planner、同输入
Live Compare、明确Replay Arena及合并Analytics均已实现。原47包推理版本不动，
独立app55包、plot11包；实际版本与许可证在results/p5_app/environment.json。

真实安装/构建问题保留：Vite将静态API图表地址当作import，改为动态src；FastAPI
原生telemetry与当前logger接口不匹配导致health500，按实际源码关闭未使用原生
instrumentation，业务实验metrics不变。http-001失败、http-002业务流程通过但未观察到
成功例、http-003完整PASS均留档，没有覆盖此前失败或调训练权重。

两景点普通请求和一个canonical化开发val请求均发生VISIT_COUNT/必访失败；随后验证
300元、09:00–18:00、3点文化请求真实成功，故宫博物院→中国国家博物馆→颐和园，
门票3000分、估算交通5764分、总8764分，13:44结束；独立validator再次通过。
初始Demo因此选3点，不用该例替代独立test成绩。早期沟通将第三站误称天坛已纠正，
原始ID/名称及全部运行以保存记录为准。

HTTP实际检查200 Replay、业务图表/统计、歧义提示、422非法输入、409并发保护及
真正顺序官方/SFT生成；模型hash固定。Python外部socket/DNS阻断时所有功能仍通过，
唯一被拒请求是控制探针。浏览器连接器两次超时后用隔离profile的Chrome158和其
实际调试协议进行点击、现场生成、回放和分析，1440px桌面、390px手机PASS；
无JS异常、HTTP错误或意外外部页面请求。实际截图检查后改进近邻标签，browser-001
和最终browser-002均保留。证据索引见results/p5_app/README.md。

## 已执行：冻结数据EDA与表示整理（2026-12-05）

`make data-eda`、`make data-eda-plots`、`make data-eda-verify`，产物在
`results/data_eda/eda-001/`；第二个全新目录 `results/local/eda-reproduction-001`
重新运行采集/绘图，12份数据/表示文件及14份PNG/SVG逐字节相同。无网络采集、
无模型权重加载、无训练/forward；只重新tokenize一条实际train样本并独立核对mask。
本次导出7张明细CSV（335/335/100/2400/2200/8690/3072行）、JSON/模板例、
7组图和哈希链，说明来源、过滤/配额、分币/分钟、合成需求、工具教学与原生监督。

核心75项+新增EDA5项+请求5项共85测试通过，Vue类型检查/生产构建通过。
HTTP检查本地9个端点和未知图404。`node application/frontend/e2e.mjs browser-003`
在隔离Chrome158点击所有数据视图、加载7图、检查1440/390px布局，并回归一次
已有SFT三点成功例（87.64元）；无JS异常、HTTP错误或外部页面请求。
Vue源码格式化后重建的scope标识/资源hash改变，最终构建再次执行browser-004并通过，
保留两轮记录。这些Demo推理不属于EDA统计，也没有重跑独立test。证据见EDA
acceptance/checks与browser-003/004。原75冻结源码/配置、数据、模型及test结果不重写；GPU未开启。

## 已执行：自行录制视频准备复核（2026-12-08）

重新启动本机FastAPI服务，`application.backend.verify_local`保存至
`results/recording_readiness/recording-001/http/`：同输入官方/SFT比较真实执行，
本次官方约1.96秒协议失败、SFT约5.17秒有效，三点87.64元/13:44。
额外两点请求约9.36秒失败，内层VISIT_COUNT、最终CALL_LIMIT/INVALID_FINAL_JSON；
完整原始响应保留。这些是录制预演，不是重跑独立test或新增效果实验。

浏览器browser-005重验Planner、Replay、全部EDA/实验图与手机布局；另针对录制流程
实际解析中文两点→生成失败→展开VISIT_COUNT→恢复三点→Live Compare，并存两张截图。
新预检`make recording-check`只做本机19个GET与资产/冻结哈希，不推理或训练；
状态TECHNICAL_READY，个人组号/声音/录屏授权和最终视频仍待用户操作。
7项应用/预检助手测试通过，用户venv Python3.12.16/55包依赖检查通过。

Mac原生avconvert在自行生成的2秒色块+音调样本上完成MOV→MP4，容器mp42、
1视频轨/1音频轨、原MOV保留；合成样本非项目视频，未采集用户屏幕/麦克风。
口播/点击稿、录屏/导出/回听清单已补齐。模型/数据/原75冻结源码不变，AutoDL未联系，
无训练/发布/推送/课程提交；完整证据与人工待办在recording-001中。

## 后续每次SFT记录必须包含

run_id、开始/结束时刻、项目与上游revision、base SHA256、所有配置、seed、数据/split/generator版本与哈希、样本数/非padding文本token/监督token/计算token、epoch/step/batch/accumulation/optimizer更新数、dtype和GPU信息、step time/峰值显存、loss/val、不可覆盖的epoch/step推理权重与恢复状态、SHA256、备份路径、Mac回传加载结果、GPU时长与真实账单。选模只用val，冻结后test单独建记录。
