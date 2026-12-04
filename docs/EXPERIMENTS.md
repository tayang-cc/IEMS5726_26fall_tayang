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

独立P2 GPU smoke后来按用户明确指示跳过；E0–E3 test完整任务评估尚未执行，不能报告规划成功率。P3正式SFT、备份回传和Mac验证的实际记录见下文；早期阶段保留当时状态。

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

## 后续每次SFT记录必须包含

run_id、开始/结束时刻、项目与上游revision、base SHA256、所有配置、seed、数据/split/generator版本与哈希、样本数/非padding文本token/监督token/计算token、epoch/step/batch/accumulation/optimizer更新数、dtype和GPU信息、step time/峰值显存、loss/val、不可覆盖的epoch/step推理权重与恢复状态、SHA256、备份路径、Mac回传加载结果、GPU时长与真实账单。选模只用val，冻结后test单独建记录。
