# P2本地准备证据（不是训练结果）

2026-12-04完成本地验收，未租GPU、未训练、未运行LLM test。P2整体仍需真实CUDA smoke、全部关键版本备份回传与Mac val。

- `acceptance.json`：LOCAL_PREPARATION_PASS，明确p2_training_acceptance_complete=false。
- `preflight.json`：本机官方权重strict-load、63,912,192唯一参数、100/20冻结数据、120条独立mask、代码/数据/config/完整依赖版本；CUDA未检查。
- `tests.json`、`unit_tests.txt`：59项本地回归，0失败/错误/跳过。包含20项准备测试和原P1的39项；checkpoint/optimizer/scaler/计费边界值仅为临时合成fixture，不是实验产物。
- `dependencies.txt`：47包实际一致性检查。
- `transfer_receipt.json`：最终AutoDL上传tar实际大小、SHA256、57文件清单、代码commit与clean标记；包含官方baseline+train/val，排除test/oracle。此tar不是课程源码ZIP。
- `extracted_stdlib_verify.txt`：实际解包目录中以Python -S验证57个文件，证明校验器不依赖已安装的ML包。
- `extracted_preflight.json`、`extracted_preflight.txt`：解包目录使用本机Mac依赖重新严格加载官方权重/检查120条mask。它不证明Linux安装或CUDA训练可运行。
- `extracted_unit_tests.txt`：解包目录20项准备测试通过，验证随包代码/依赖文件闭合。
- `source_hashes.json`：本次验收项目源码/config/锁/Makefile的逐文件哈希；P1历史哈希记录不覆盖。
- `attempt01_sandbox/`：首次验收59项本地回归已通过，解包CPU预检因Mac沙箱OpenMP共享内存错误179退出的原始证据；正常本地权限下重跑通过。
- `candidates/`：被后续恢复边界修复替代的首个本地候选包哈希；原包仍保存在output/autodl/candidates，未训练。
- `preflight_initial.json`：实现早期预检历史，最终代码身份以preflight.json为准。

复验入口：`make p2-verify`。真实AutoDL操作、成本参数、断点与Mac回传步骤见`docs/AUTODL_SMOKE.md`；GPU命令当前都为待执行示例。
