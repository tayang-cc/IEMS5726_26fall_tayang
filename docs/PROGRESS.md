# 项目进度

最后更新：2026-12-04（Asia/Shanghai）。**P0、P1均验收通过；P2尚未开始。** 仅记录已发生的运行，不将计划写作结果。

## 当前约束

- 官方MiniMind-3 Dense full_sft为唯一训练起点，仅全参数领域SFT。
- 没有Pretrain、tokenizer训练、任何RL或奖励模型；没有租GPU/计费、训练、远端推送或模型发布。
- 机器实测M1 Pro、32GiB；Mac CPU FP32默认推理，训练仅在后续获授权的AutoDL。
- 首城北京，单人一日、2–4景点，计划约100个POI；未扩大到酒店/多城/订票。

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
- [x] 北京335条、关键字段无缺失、12类、无跨夜时段；中央范围247候选，P1计划选约100条。尚未生成最终子集。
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
- [x] 自训模型链接明确“尚未训练/发布”，没有虚假权重或效果。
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

### 当前局限与调整

- 本轮100条为smoke，全部带一个以名称表达的必访点；正式数据还需扩展普通需求、排除条件和更多组合，不等于2000条正式训练集。
- 同名子串可能先匹配另一景点，已改为完全名称匹配优先、再按ID稳定排序，并加入测试。
- 3个高票价必访候选在本轮预算范围内未构成可行任务，丢弃并留记录；没有误标全局无解。
- 3072的GPU显存/吞吐、训练费用与学习效果均未实测。CPU无梯度forward不是训练；没有val/test模型成功率。

### 下一步：P2准备（未启动训练）

准备CUDA SFT薄包装、显式官方起点严格校验、版本化step/epoch保存、完整恢复状态/RNG、验证与Mac回传校验，再提供可审核上传包/命令。GPU报价和成本上限确定、用户授权计费后才运行100条smoke。当前不直接运行上游默认pretrain入口。

### 后续待外部核对（P2或最终提交前）

- Blackboard准确截止时刻、组号/组队登记和AI使用规则；PDF只给12月17日。
- AutoDL真实卡价/可用GPU及用户计费授权；尚未查询控制台/租卡。
- 最终权重/衍生数据发布位置及用户授权；当前未发布。

## 阶段总览

| 阶段 | 状态 | 证据/剩余门槛 |
|---|---|---|
| P0 | 完成，通过 | acceptance.json、SOURCE_AUDIT、真实原始探针 |
| P1 | 完成，通过 | 100 POI、三工具、独立验证、100 train/20 val/20 test，39测试及完整验收证据 |
| P2 | 未开始 | P1通过、GPU授权、smoke/备份/Mac回载 |
| P3 | 未开始 | 真实正式SFT及版本化归档 |
| P4 | 未开始 | 锁定test、E0–E3对照、真实指标/失败分析 |
| P5 | 未开始 | 本地Planner/Arena/分析，实际工具事件与离线Demo |
| P6–P7 | 未开始 | 模型链接、报告/视频/ZIP、VeriGuide和课程提交核对 |
