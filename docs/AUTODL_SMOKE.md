# P2 AutoDL Smoke SFT 操作说明

后续更新：用户已于2026-12-04明确要求跳过本页的独立100条smoke，检查后直接正式训练；本轮操作和预算豁免以DIRECT_FORMAL_SFT.md为准。本页保留原smoke方案，不代表已经执行。

2026-12-04。**本地准备已实现，以下云端安装/训练/恢复/回传命令尚未在GPU上执行。P2训练验收未完成。** 当前没有租卡、训练结果或费用。先核对控制台实际GPU/环境/报价和授权上限，再启动计费；不要提前开机等待准备代码。

## 1. 已准备好的内容

- 官方MiniMind-3 Dense full_sft起点；仅全参数领域SFT，无Pretrain/RL/tokenizer训练入口。
- 固定100 train/20 val、3072 tokens；batch4、accumulation1、1epoch、LR1e-5、seed42；预期25个minibatch/更新组（FP16 overflow可能跳过优化器更新，逐次记录）。
- CUDA AMP：原生支持时BF16，否则FP16+GradScaler；所有参数FP32更新。确定性设置、独立数据顺序、Python/NumPy/Torch CPU/CUDA RNG恢复。
- 默认仅预检。--execute仍强制Linux、单张可见CUDA卡、锁定Torch/CUDA和官方起点；禁止Mac/CPU/MPS训练。
- step0及每5组/epoch末保存独立目录：FP16推理weights.pth、FP32模型+optimizer/scaler/RNG/progress恢复resume.pth、SHA256。latest与best_trained分别指向已提交版本；step0官方副本不当自训best。
- token加权val loss、每步loss/LR/耗时/目标与计算token/显存/overflow/费用估算日志；仅val，不读test。

## 2. 本地命令（可执行，不训练）

```bash
make p2-preflight
make p2-tests
make p2-bundle
make p2-verify
```

输出output/autodl/minimind-travel-p2-smoke.tar.gz和results/p2_preparation/transfer_receipt.json，后者记录实际大小、SHA256和全文件清单。包内包含官方baseline权重、固定tokenizer/兼容代码、Linux锁文件、train/val、配置/许可/说明；**没有test请求、test oracle、凭据、缓存或其他上游权重**。

make p2-verify会在临时目录真实解包、以Python -S验证标准库校验入口、复验strict-load/120条mask并执行随包准备测试；本地全套回归记录另存results/p2_preparation，不覆盖P1历史证据。验收仅代表本地准备通过。

该tar是云端训练传输包，含官方baseline；**不是课程源码ZIP**。课程ZIP仍不得包含权重或恢复状态。新版本用新的P2_BUNDLE和P2_RECEIPT路径/文件名，不能静默覆盖旧包；训练脚本也不自动租卡/开机/发布/关机。transfer_manifest保留打包时的项目Git commit/dirty标记及每个实际文件的哈希，云端无.git目录时仍能追溯来源。

## 3. 云端环境与上传（待执行）

目标Linux x86_64、Python3.12、PyTorch2.6.0/CUDA12.4，单卡3090 24GB优先，但以实际可用卡/价格为准。Linux依赖单独解析为requirements-linux.lock（61包，包含CUDA依赖）；未在Mac安装该文件。使用兼容的既有镜像可减少准备时间，具体镜像可用性尚未核实。

[PyTorch官方旧版本说明](https://pytorch.org/get-started/previous-versions/)列有2.6/CUDA12.4构建；本包Linux锁解析也明确包含CUDA12.4依赖。不能直接复制Mac虚拟环境。[AMP文档](https://docs.pytorch.org/docs/2.6/amp.html)对应本入口的autocast/GradScaler；[可复现性说明](https://docs.pytorch.org/docs/2.6/notes/randomness.html)指出不同平台/版本不保证完全一致，当前承诺是固定环境的状态保存与顺序恢复，CUDA连续/断点训练等价仍须实测。

AutoDL标准容器的数据目录通常为/root/autodl-tmp；Pro实例的磁盘规则不同，需在控制台确认实例类型。官方提醒本地盘没有冗余保证，关键数据要另备份；参见[环境目录](https://api.autodl.com/docs/env/)、[实例Pro数据](https://www.autodl.com/docs/instance_pro_data/)。不能把“关机保留数据”当作已完成持久化备份。

在你确认的存储目录上传tar。以下路径只是待执行示例，不在本机运行：

```bash
cd /root/autodl-tmp
# 先将Mac上传包的SHA256与transfer_receipt.json中的值比对
sha256sum minimind-travel-p2-smoke.tar.gz
tar -xzf minimind-travel-p2-smoke.tar.gz
cd minimind-travel-p2
python3.12 -m source_code.training.bundle verify

# 使用独立虚拟环境；安装可能下载数GB CUDA wheels，准备时间也可能计费
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-linux.lock
.venv/bin/python -m pip check
CUDA_VISIBLE_DEVICES=0 .venv/bin/python -m unittest source_code.tests.test_training -v
CUDA_VISIBLE_DEVICES=0 .venv/bin/python -m source_code.training.train_sft \
  --require-cuda --output preflight_cuda.json
```

包校验可在安装ML依赖之前执行；它只需要Python3.12标准库。最后的CUDA预检只做前向，不更新参数。检查其实际GPU、CUDA、BF16、单卡可见性、内存信息。训练前需至少16GiB空闲用于版本化保存及第二份完整副本；同一磁盘副本仍不能替代Mac备份。

## 4. 唯一Smoke训练命令（待授权后执行）

先填写控制台实际小时价、批准上限、**实际计费开始时间**（含时区），不能用脚本启动时刻掩盖安装/上传耗时。下面故意没有填造价格或开始时间，未填写会拒绝执行。

```bash
# 在云端项目根目录，填入实际值，例如带+08:00或Z的ISO时间
TRAVEL_GPU_RATE='填写控制台每小时GPU单价'
TRAVEL_COST_CAP='填写批准的人民币上限'
TRAVEL_BILLING_START='填写控制台实际计费开始ISO时间'
TRAVEL_RUN='models/travel/smoke-001'

CUDA_VISIBLE_DEVICES=0 .venv/bin/python -m source_code.training.train_sft \
  --config source_code/configs/sft_smoke.json --execute \
  --run-dir "$TRAVEL_RUN" \
  --hourly-rate-yuan "$TRAVEL_GPU_RATE" --cost-cap-yuan "$TRAVEL_COST_CAP" \
  --billing-start-utc "$TRAVEL_BILLING_START"
```

费用保护根据输入小时价/开始时间估算GPU租用，预留180秒备份窗口并在更新组前检查。**停止计算不等于停止AutoDL计费**，磁盘/网络等也可能另收费；实际账单需手工保存。程序不能承诺代平台强制封顶。达到阈值后仍需备份并在控制台停止计费。

每次运行只能使用新run-dir，--resume才可继续已有run。标准25组预计得到step0、5、10、15、20、25共6个不可覆盖版本。训练状态、所有配置、tokenizer、精确源码/依赖快照一起保存；参数量和所有可训练标志需与官方一致。

监测events.jsonl/status.json：无NaN/OOM、有效优化器更新、训练loss实际趋势、val loss及保存成功。loss不下降或val无改善须如实记录；best_trained不是提升保证。没有完成Mac回载/val试跑不能宣称P2通过，不能启动正式2000条训练。

## 5. 中断、OOM与恢复

完整checkpoint只在更新组边界提交；中途打断/异常时，用最后latest.json，不把未保存的内存进度当已归档。日志保留session_id，可区分中断前未提交步骤与重跑步骤。状态包含真实参数更新次数与FP16 overflow跳过次数。

同一环境、代码、数据、配置下，在原命令增加--resume。模型、optimizer、scaler、RNG、epoch/下一batch一同恢复；不重新从官方权重覆盖恢复结果。保存是原子目录发布+哈希校验，拒绝重复命名和身份不一致。

OOM先停止、保存错误和已提交权重，再拷贝配置另存为batch2/1的新配置并使用**新run-dir**从相同官方起点重试；不能改同一恢复run的batch/长度/seed。3072来自真实完整轨迹，不能以截断关键答案来省显存。确定性算法不支持时保留错误，不能静默关掉确定性假装原配置通过。

若程序在写checkpoint时中断，隐藏.saving-*是未提交临时文件，不能当可恢复版本。恢复只用已验证的latest；不自动删除任何关键checkpoint或官方baseline。

若目录已经完整发布、仅latest/best指针尚未更新，--resume会在持有run锁时校验所有完整版本并修复指针；合成中断测试覆盖这个边界。已存在latest指针的哈希损坏仍会报错，不静默掩盖损坏。

## 6. 第二份副本与Mac回传（待训练后执行）

结束或中断后，程序先释放run文件锁，再执行：

```bash
.venv/bin/python -m source_code.training.backup copy \
  --run-dir models/travel/smoke-001 \
  --destination /root/autodl-fs/light-travel/smoke-001-backup-v1
```

destination须由你确认有权限、空间且可持续保存；/root/autodl-fs是否挂载/收费以控制台为准。也可用其他明确的存储位置。同名旧副本若不含新增checkpoint会报错，需新版本名，不把旧备份当最新。备份包括所有关键推理/恢复状态、context/provenance、tokenizer/config、日志/状态及backup_manifest.json。

根据[官方下载说明](https://www.autodl.com/docs/down/)，在Mac用实际SSH地址/端口下载整个备份文件夹，或用FileZilla；不要在代码/日志写密码/token。以下占位值必须换成控制台信息：

```bash
# 在Mac执行；不用把SSH密码写进命令
scp -r -P YOUR_PORT root@YOUR_HOST:/YOUR_CONFIRMED_BACKUP_PATH \
  /Users/tayang/Downloads/term1/IEMS5726/light-travel/models/returned-smoke-001

# Mac项目根目录：先验证所有SHA并strict-load每个推理权重/最新恢复模型
.venv/bin/python -m source_code.training.backup verify \
  --directory models/returned-smoke-001

# 再用隔离val试跑NLL及最多3个真实首工具调用探针（不读test）
.venv/bin/python -m source_code.training.evaluate_returned \
  --directory models/returned-smoke-001 \
  --output results/returned-smoke-001-val.json
```

校验会写mac_verification_receipt.json。checksum-only云端副本验证不等于Mac加载验收；需要所有关键推理checkpoint可加载、最新恢复payload包含optimizer/scaler/RNG/progress。val loss和首调用输出按真实结果记录，不把首调用解析率当完整旅行成功率。

## 7. P2真正通过的证据

只有实际100条CUDA smoke完成、真实loss/时间/峰值显存/账单、全部关键版本和恢复状态回传并校验、Mac加载/val试跑通过，才能在PROGRESS标P2完成。CUDA中断/连续训练等价目前未测试，本地只验证合成序列化状态、随机数和样本顺序往返；它们不是训练结果。

若成功，依据真实step时间/计算token外推下一轮成本，再讨论正式训练规模。现在没有吞吐/费用/准确率数据。所有正式训练、远端推送、模型/数据发布继续需用户授权。
