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

P2 smoke SFT、P3正式SFT、E0–E3 test评估尚未执行；没有自训checkpoint、训练曲线、任务成功率、GPU费用或改进结论。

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

## 后续每次SFT记录必须包含

run_id、开始/结束时刻、项目与上游revision、base SHA256、所有配置、seed、数据/split/generator版本与哈希、样本数/非padding文本token/监督token/计算token、epoch/step/batch/accumulation/optimizer更新数、dtype和GPU信息、step time/峰值显存、loss/val、不可覆盖的epoch/step推理权重与恢复状态、SHA256、备份路径、Mac回传加载结果、GPU时长与真实账单。选模只用val，冻结后test单独建记录。
