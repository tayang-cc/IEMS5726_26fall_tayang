# 本轮直接正式SFT

2026-12-04：用户已自行启动AutoDL实例并授权连接，报告单价1.88元/小时；随后明确“不用管预算”及“不用smoke test，检查一下没问题直接开始训练”。因此本轮不执行独立100条smoke，直接在检查通过后进行原计划范围内的正式领域SFT。此用户指示替代早期规范中本轮必须先做smoke和人工预算上限的要求；没有改变官方MiniMind-3、全参数SFT、单城一日、本地Demo的核心目标。

## 本轮固定计划（已执行，结果见末节）

- 数据formal-v1：2000 train、200 val、200隔离test请求（没有test SFT）；只上传train/val。
- 从同一官方full_sft_768.pth重新开始；2epochs、LR1e-5、batch4、accumulation1、3072、seed42，BF16优先；原预计1000更新组，实际已完成1000次有效更新。
- 正式训练前：真实工具逐条重放、分组/初始heldout保护、全部监督mask/长度、官方权重strict-load/shift、固定Linux安装、CUDA前向及单卡/BF16检查。检查不更新参数，不冒充训练验收。
- 保留step0、首个实际更新、每epoch末及最终推理权重和完整恢复状态（配置默认每500组保存），使用独立目录和SHA256，不覆盖旧版本。训练过程持续监测有限loss、梯度、显存、overflow和val；失败真实记录，不标成功。
- 所有关键版本先复制到已确认存在的独立文件存储，再全部回传Mac、逐文件哈希/strict-load，并用本轮val验证。实际模型效果与是否提升单独记录；test不用于选模。
- 本轮只做这次正式SFT，不自动扩展为5000条、更多epoch、其他模型/算法或远端发布。

## 真实成本记录

单价来自用户：1.88元/小时；用户明确取消预算上限，因此使用显式--no-cost-cap，日志中cost_cap_yuan=null，不填造一个很大的“预算”。实际租用开始时间未提供，首次成功SSH观察时间为2026-12-04T14:41:01Z（北京时间22:41:01）。仅能从这个已观察时刻估算部分GPU租用成本，不能把它称作实际开机时刻或完整账单。最终账单仍未获取。

真实实例检查：Python3.12.3；GPU报告NVIDIA GeForce RTX4090、24564MiB、driver595.91.07、BF16可用；预装torch2.5.1+cu124，非截图中的2.8，因此独立venv按项目锁安装torch2.6.0/CUDA12.4。数据盘50G；独立/root/autodl-fs挂载200G文件存储。未将密码、token或GPU UUID写入项目文件。

首轮安装使用镜像默认阿里源，因缺少锁定idna3.21而失败；同一哈希锁改用PyPI官方索引重试，但wheel下载停滞。只读核实清华源含idna3.21后换源继续，依赖版本和SHA256不变。真实安装和训练记录后续写入results/p3_formal。

pip网络流持续停滞后，使用prepare_linux_wheels.py并行下载原锁中匹配Linux/Python3.12的wheel，逐个验证原SHA256，再离线安装。镜像内版本完全一致的CUDA分发包先按其RECORD逐文件SHA256校验，再复制到独立venv，避免重复下载；不修改base环境，不继承其他全局Python包。下载/复制回执随运行记录保存。

## 实际完成与本地验收（2026-12-05）

用户随后要求停止Mac离线依赖方案；最终所有剩余依赖均在服务器安装，Mac保持独立47包环境。清华/PyPI超时后复用服务器36个已核验wheel，按RECORD核验同版本CUDA包，使用`prepare_dependency_upload.py`在服务器分段下载其余13包。修复分段临时路径冲突后，全wheel SHA256符合原锁，61包版本/import、pip检查、22云端准备测试和batch4×3072 CUDA无梯度前向通过，随后才启动正式SFT。网络加速说明仅用于GitHub/HF，不当作PyPI镜像；实测当时代理connection refused已保留记录。

formal-001训练进程于北京时间00:28:36–00:32:15完成，219.4805秒、2epochs/1000有效更新，无overflow/NaN/OOM，CUDA分配峰值7,044,913,664 bytes。200条GPU val NLL由官方起点0.694742降至0.019217，按val选group1000；不代表完整任务成功率。

group0/1/500/1000四个推理和恢复版本均保留；独立文件存储及Mac对80文件逐项SHA256通过。最终本地`models/travel/formal-001/`；全部4个推理及4个FP32恢复模型strict-load、optimizer状态检查通过。Mac CPU FP32的200条val NLL为0.0191881893，3条首调用可解析。用户已关闭实例，后续不依赖云卡。

训练进程时段按1.88元/小时折算0.1146元；首次成功连接至训练结束部分时段折算3.4853元，均不是完整账单。真实开机时刻、回传后完整费用仍未知。技术验收`results/p3_formal/acceptance.json`为PASS，最终账单待补；完整任务评估、CUDA恢复更新等价与模型发布尚未完成。模型卡和全部证据见`MODEL_CARD_FORMAL_001.md`与`results/p3_formal/README.md`。
