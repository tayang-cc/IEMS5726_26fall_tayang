# 完整任务评测协议

P4使用本地CPU FP32、greedy、seed42、4 threads，官方模型和formal-001共享
同一system prompt、原生template、三工具、独立validator、数据库和用户请求。
模型看不到kind、split、参考ID、oracle或专家assistant答案。结构化请求只供
工具执行器强制原始预算/时间/必访/排除约束，模型看到自然语言需求。

最多5次真实工具调用、6次assistant生成、每次256新tokens、每任务1536生成tokens，
上下文上限4096（含预留输出）。120秒任务上限在生成边界检查；单次生成由token数
约束，不承诺中途硬中断。失败、超限、无计划都留在指标分母。模型加载和8-token
预热单独记录，不计入任务延迟；CPU无训练或外部API。

| 模式 | 实际行为与归属 |
|---|---|
| E0 | 请求约束导出的至多5候选上独立专家枚举；真实执行工具并验证。是数据/环境参考，不是LLM成绩，也不证明任意候选集之外全局无解 |
| E1 | 官方full_sft，严格加载固定SHA256，统一控制器实际多轮推理 |
| E2 | val选中的formal-001 group1000，同E1控制器与限制 |
| E3 | 复用E2真实trace，仅在已有有效create结果或已观察到工具全局无解证明时由系统整理final JSON；不额外推理/查询/换ID/找路线。不成功时保留失败 |

E3保留original_final、original_assessment、是否修复、耗时及E2源路径；新增效果
归为系统增强，不能称SFT提升。其延迟包含复用的E2完整推理时间和系统整理开销。

成功final必须含真实工具确认的同序ID、准确总费用和结束时间，并经独立validator
验证；只输出看似合理的JSON不算成功。无解必须有实际工具返回且独立重算一致的
全局下界证明，reason一致并有非空suggestion。普通偏好是软指标，单独报覆盖率。

## 开发验证与冻结

先在formal-v1前6条val上实机检查控制器，结果见`results/p4_dev/val-001/`。
E0为6/6，E1为0/6，E2及E3均3/6；可行任务E2为2/5、无解正确拒绝1/1。
样本极少且属于开发val，不是测试集效果。真实失败包括时间参数格式错误、
所选数量不满足约束、重复失败调用；原始输出保留，没有据此追加训练。
75项本地测试通过，包括无工具证据的虚构终答拒绝、不可放宽预算、无解证明、
调用/token限制及分母保留。val-001精确源码均按运行前SHA256保存，未覆盖旧结果。

正式test必须全量200任务（170可行/30有全局无解证明）。冻结时保存数据/源码/
config/模型hash、prompt/schema、任务ID、Git状态和精确源码副本；后续运行拒绝
变动身份。测试oracle仅在四组全部trace存在后的summary阶段读取计分，绝不喂给模型。
模型参数、prompt、解码与工具限制不根据test结果调整；发现问题先保留记录。

```bash
make p4-freeze EVAL_RUN=results/p4_test/test-001
make p4-run EVAL_RUN=results/p4_test/test-001
make p4-summary EVAL_RUN=results/p4_test/test-001
```

每任务原子保存，意外中断可用同一冻结版本继续缺失任务；不会覆盖已完成trace。
模型每次加载/预热独立保存在runtime时间戳文件。summary保留全部模式的逐任务JSONL、
metrics.json及summary.csv。重现旧版本时使用冻结Git版本/源码副本，不混入后续修改。

主要报告可行任务成功绝对数/全部可行数、不可行正确拒绝数/全部不可行数，另报
全部任务正确率。工具JSON、合法工具名、typed参数有效、实际执行ok各有明确分母；
未知ID/重复/工具超时按已执行调用计数。预算/时间/偏好/必访/排除在全部适用可行
任务上报告，没有有效计划计失败；另给有效计划内偏好覆盖。延迟报均值/中位/P95，
按景点数、类型、必访/排除与偏好分层，保留失败类型和终止原因。

## 真实图表

绘图环境与推理环境分离，11包哈希锁在requirements-analysis.lock：

```bash
UV_CACHE_DIR="$PWD/.cache/uv" uv venv --python .venv/bin/python .venv-analysis
UV_CACHE_DIR="$PWD/.cache/uv" uv pip sync --python .venv-analysis/bin/python --require-hashes requirements-analysis.lock
make p4-plots EVAL_RUN=results/p4_test/test-001
```

Matplotlib从实际1000更新日志和metrics生成PNG/SVG/PDF，不平滑验证点、不填造结果。
训练图的25更新汇总按监督token加权，原始minibatch曲线同时保留。数据快照、票价
和估算交通仍有SOURCE_AUDIT中的现实准确性局限。

## test-001实际结果（2026-12-05）

冻结commit `a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c`、身份
`ab22b954dcd424375eac994bd4a0543a3e8d842a35784a928df92f42786894fd`。
全部200任务已完成，测试后没有改模型、system prompt或controller再重跑test。

| 模式 | 可行成功 / 170 | 无解正确拒绝 / 30 | 全部正确 / 200 | 平均 / P95秒 |
|---|---:|---:|---:|---:|
| E0离线专家 | 170 | 30 | 200 | 0.0028 / 0.0126 |
| E1官方 | 0 | 0 | 0 | 3.2296 / 7.1905 |
| E2 SFT | 49（28.8%） | 23（76.7%） | 72（36.0%） | 7.8411 / 9.3680 |
| E3系统整理 | 49（28.8%） | 26（86.7%） | 75（37.5%） | 7.8415 / 9.3683 |

E1/E2工具JSON有效为292/311、1010/1020；typed参数有效81/311、940/1020。
E3只恢复了3条已有全局证明但终答未正确结束的拒绝，没有额外有效路线。
E0是构造任务候选池内的专家参考，不是通用旅行规划上界。

自训可行任务2/3/4点成功22/68、15/56、12/46。112/200任务曾出现景点数量
违规，28时间越界、23开门时段、23预算、3漏必访（非互斥）。91条E2记录以调用
上限终止；细节与原始案例见failure_analysis.json，不用低token loss掩盖这些失败。

800条终答和2780真实工具事件已独立重算/重放，75份源码快照、400初始prompt、
实际SQLite文件与两个权重哈希核验通过。证据与索引位于
`results/p4_test/test-001/`。P5初始三点现场示例是特意选取且实际验证成功的演示例，
不会替代这里全部任务分母；其输入由确认后的表单生成，原始两点失败仍保留。
