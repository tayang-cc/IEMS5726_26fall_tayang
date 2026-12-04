# MiniMind-Travel — Codex 项目实施规格与交接文档

> 版本：v1.0 · 2026-12-04  
> 项目：CUHK IERG4320 / IEMS5726A — Data Science in Practice (2026–27)  
> 英文题目：**MiniMind-Travel: A Lightweight Travel Planning Agent via Supervised Fine-Tuning**  
> 本文档是实施需求与验收标准，不是已完成实验报告。所有拟定规模、成本、阈值均须通过实际运行验证。

## 0. 给 Codex 的工作指令

你是本项目的实施工程师。阅读本文件与课程原始 PDF，检查现有工作区、Git 状态、环境和参考仓库；不要假定任何代码、模型、数据已存在。先提交可执行的分阶段计划及兼容性检查结果，再按阶段实现和测试。每完成一个阶段，更新 `docs/PROGRESS.md`、真实运行记录、已知问题及下一步；保持小步、可回滚的修改。优先完成稳定的最小可用版本，不为追求功能数量牺牲可靠性。

- 硬约束：**仅做 SFT 后训练，不做任何 RL、GRPO、PPO、DPO、CISPO、PRM、Reward Model、重新预训练或重新训练 tokenizer**。
- 使用官方 MiniMind-3 Dense 小模型作为起点，用户自己的贡献是领域数据、SFT 权重、任务环境、独立评估和应用。不得将第三方权重冒充自训权重。
- 本地机器为 Apple M1 Mac、32GB unified memory；训练只能在 AutoDL 租用 NVIDIA GPU 上进行。开发、CPU/MPS 推理、前后端和最终 Demo 应在 Mac 本地运行，不依赖持续租用 GPU。
- 课程截止 2026-12-17。优先保住可运行系统、可下载自训模型、可信实验结果、完整提交物。
- 不未经用户授权购买云资源、启动计费实例、发布私有数据/权重或推送远端；不将 API token、凭证、个人信息写入代码或日志。不得自动执行真实旅游预订或支付。
- 不编造运行结果、准确率、训练成本或训练曲线。尚未执行的命令标注为示例；性能未提升也应如实记录。
- 禁止在未完成 smoke test 前启动大规模训练；不得自行扩大项目为 RL、全城市多日复杂规划、实时订票、微服务集群或大模型迁移。遇到阻塞先缩小任务范围，记录原因。

## 1. 项目目标与核心研究问题

目标：将约 64M 参数的 MiniMind 通过领域 SFT 适配为能够理解用户自然语言旅行需求、调用离线旅游工具并生成结构化可验证行程的小模型。展示模型从官方基线到专项微调后的能力变化。

研究问题：在相同模型架构和相同推理环境下，高质量的领域监督数据（尤其是多轮工具交互与错误修复样本）能否改善小模型的工具调用、约束满足和旅行规划任务成功率？能否以很小训练成本实现 M1 Mac 本地部署？

用户输入：城市、预算、旅行偏好、起止时间等自然语言需求。输出：结构化景点安排、路线图、时间轴、费用明细、偏好与约束验证、可见的实际工具调用记录；失败或不可行时明确说明，不捏造地点或价格。

定位：离线、基于固定数据快照的旅行规划研究与课程演示系统，不是实时旅游预订服务。实际价格、营业时间与交通状况不保证实时准确，界面应显著标注数据快照日期、模拟字段及估算性质。

## 2. 已确定与待验证的技术决策

| 项目 | 决策 |
|---|---|
| 基座 | MiniMind-3 Dense 约64M；优先官方 `full_sft_768.pth`（不是 pretrain 随机初始化） |
| 训练 | 原生 PyTorch 全参数领域 SFT，所有参数可更新；LoRA 仅作为时间充足时的可选对照，不是交付前提 |
| 模型架构 | 不改 Transformer、词表或 chat template；固定 MiniMind commit、tokenizer 和模型配置 |
| 训练平台 | AutoDL 单卡 RTX 3090 24GB 优先；显卡租用价格以实际控制台为准 |
| 推理 | PyTorch CPU 保底，MPS 可用时加速；FP32 CPU 兼容优先，MPS dtype 实测 |
| 数据 | ChinaTravel 优先；必要时用有来源的公开 POI 数据补充坐标或字段；Agent-STAR 作为数据合成/可行性检查参考 |
| 后端 | Python + FastAPI + SQLite；Pydantic 校验；SSE 可选用于实时事件流 |
| 前端 | Vue 3 + Vite + TypeScript；Leaflet 地图、ECharts 图表；如工期不足以 Streamlit 实现同等核心功能 |
| 模型发布 | Hugging Face 或 ModelScope，至少有可访问的自训 checkpoint 与加载说明 |
| 最终 Demo | 本地可运行，地图、行程、费用、实际工具记录、官方 vs 自训模型对比 |

目前没有实测 MiniMind 与 ChinaTravel 的集成效果、Mac 推理速度、AutoDL 训练吞吐量。所有版本号、文件名、API 及下载权限须在实施前核实。不能假设每个上游文件都仍存在，也不能把其他仓库的训练数据格式直接当成 MiniMind 格式。

## 3. 参考资料与来源核验

- MiniMind 源码：https://github.com/jingyaogong/minimind
- 官方 PyTorch 权重：https://huggingface.co/jingyaogong/minimind-3-pytorch/tree/main
- 官方模型：https://huggingface.co/jingyaogong/minimind-3
- 官方训练数据（如需参考原生工具调用格式）：https://huggingface.co/datasets/jingyaogong/minimind_dataset
- ChinaTravel：https://github.com/LAMDA-NeSy/ChinaTravel
- ChinaTravel 数据：https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel
- ChinaTravel 项目主页：https://sh-jj.github.io/ChinaTravel/
- Agent-STAR：https://github.com/WxxShirley/Agent-STAR
- Agent-STAR 数据：https://huggingface.co/datasets/xxwu/Agent-STAR-TravelDataset
- Agent-STAR 数据库：https://huggingface.co/datasets/xxwu/Agent-STAR-TravelDatabase

第一阶段输出 `docs/SOURCE_AUDIT.md`，列出各来源链接、commit/revision、访问状态、许可证、实际文件列表、数据字段、样本量及用途。尤其核对 ChinaTravel 是否存在可用的城市、POI 坐标、营业时间、票价、交通数据，是否允许衍生数据发布；缺失的字段明确补充来源或标为模拟，不伪造真实字段。Agent-STAR 不要求下载训练权重，也不要求复制完整环境；仅参考其合成和约束方法。不要直接复用其完整长程任务作为 64M 训练主集。

## 4. MVP 范围与任务环境

### 4.1 首版范围（建议）

- 先选一座数据字段相对完整的中国城市（例如北京，但需由数据审计决定），约 50–150 个景点；支持一天、2–4 个景点，中文需求，1 人旅行。
- 硬约束：城市、总预算、起止时间、指定必访/排除地点（后两项在基础稳定后添加）；软偏好：历史文化、自然、艺术等类别。
- MVP 仅核算门票、离线交通估算等明确包含的费用；如餐饮未建模，界面不得宣称含餐饮总预算。酒店、多城市、航班、真实预订与实时查询不在 MVP 内。
- 第二城市、两天规划、酒店/餐厅等只在核心功能稳定且时间充足时扩展。复杂任务超出范围时说明限制，不假装成功。

### 4.2 数据库与约束求解

建议 SQLite schema：`cities`、`attractions`、`travel_times`（可选预计算）、`sessions`/`tool_events`（可选）。POI 包含稳定 ID、城市、名称、类别、lat/lon（允许缺失但不展示伪造坐标）、票价分币整数、开放时段、建议停留分钟、来源、更新时间与估算标识。禁止使用浮点金额直接判定边界；缺失不等于零。

确定性 solver 作为数据生成专家：枚举或 beam search 候选集合与顺序，计算停留时间、营业时间、路线时间与总费用，过滤违反硬约束的方案，按偏好覆盖、路线成本等排序。使用小规模候选集避免组合爆炸。若无可行解，生成明确定义的不可行任务和澄清/调整建议。测试 ground truth 由独立校验器计算，允许多个正确行程，不把某个专家 ID 顺序当唯一答案。

路线：有可靠离线旅行时间数据则使用；否则以地理距离加明确的估算速度计算，地图采用点位与连线示意，标明非真实导航。使用 Leaflet 时准备本地静态底图/GeoJSON 或无瓦片的本地简图保底；不能假设在线地图瓦片可离线使用，不未经许可缓存第三方瓦片。

### 4.3 工具接口（首版固定三种）

| 工具 | 输入示意 | 输出与限制 |
|---|---|---|
| `search_attractions` | `city`, `categories`, `max_price`, `limit` | 少量候选 POI、ID、属性；稳定排序，不暴露隐藏答案 |
| `get_attraction` | `ids` | 详细费用、营业时间、坐标、停留时间；只接受数据库存在的 ID |
| `create_itinerary` | `attraction_ids`, `start_time`, `end_time`, `budget` | 根据用户原始约束核算模型选择的 ID/顺序；返回详细行程或结构化错误，不偷偷替换模型的选择 |

统一工具 schema、序列化及执行器，训练、评测、应用共用。服务端以用户真实约束为准，不能通过模型传入更高预算来绕过检查。工具结果长度限制，最大 3–5 次调用，超时、非法 JSON、重复调用、未知 ID 有明确错误；不使用 `eval`、shell 或任意 SQL 执行模型文本。

模型负责选择工具及参数、候选地点/顺序、必要时修复；程序负责准确查数、计算、验证。确定性 solver 不在主实验中偷偷替模型决策，否则无法归因于 SFT。若添加 solver 辅助/约束修复，须作为独立增强模式评估并在界面标注。

## 5. Data Engineering 与 SFT 数据

### 5.1 数据生成与隔离

建议建立 `raw -> cleaned -> task_specs -> expert_trajectories -> native_sft_jsonl` 的可复现流水线。原始数据只读，生成程序参数化并固定随机种子。以城市、预算区间、偏好、时间段、任务难度等采样可行/不可行任务，再用专家生成工具调用、真实工具返回以及最终结构化结果。优先规则生成，不默认花费教师 API；语言模板多样化，加入自然表达与复合约束，禁止仅靠复用固定句式。

先按规范化任务键（约束组合、目标景点集合/候选条件等）分组切分 train/val/test，再做改写和增强；同一原始任务或其改写不得跨集合。按需保留未见模板及组合的测试子集，防止记忆模板。训练数据中不得出现 test ground truth 或完整测试轨迹。所有数据关联 `task_id`、split、seed、generator_version；元数据另存，勿直接塞进上游 loader 未知字段。

| 数据集 | 初始规模（规划） | 用途 |
|---|---:|---|
| Smoke SFT | 100 | 检查格式、loss mask、快速过拟合、训练保存 |
| 正式 SFT | 2,000 起步，稳定后可扩展至约 5,000 | 领域适配 |
| Validation | 150–200 | 选择 epoch、超参数、数据配比 |
| Test | 200–300 | 最终锁定独立评估；不调参 |

建议数据配比（不是硬性）：需求理解 30%、工具调用 30%、完整规划 25%、错误修复/不可行处理 15%。可选少量通用工具调用 replay 防遗忘，需检查许可证及训练集隔离；不默认引入大型通用数据。

### 5.2 原生 MiniMind 训练格式（必须实测）

已查看当前上游 `dataset/lm_dataset.py::SFTDataset` 与 `model/tokenizer_config.json`：loader 定义 `conversations` 数组，每条 message 支持 `role`、`content`、`reasoning_content`、`tools`、`tool_calls`（后几个字段可为空）；`tools` 和 `tool_calls` 以 JSON 字符串读取后 `json.loads`，`system.tools` 进入 chat template，`assistant.tool_calls` 被渲染为 `<tool_call>`，`tool` 消息被渲染为 `<tool_response>`。应使用原生字段，不同时在 content 中手拼同一 tool call，避免重复。以实际锁定 commit 的 loader 为准。

以下为单条 JSONL 的**可读缩写示例**，使用的景点、金额为虚构数据；实际转换器必须输出完整工具 schema、真实环境结果、后续调用和 final answer。

```json
{"conversations":[{"role":"system","content":"你是离线旅行规划助手。","tools":"[{\"type\":\"function\",\"function\":{\"name\":\"search_attractions\",\"description\":\"检索景点\",\"parameters\":{\"type\":\"object\",\"properties\":{\"city\":{\"type\":\"string\"}},\"required\":[\"city\"]}}}]"},{"role":"user","content":"我想在北京玩一天，预算300元，喜欢历史文化。"},{"role":"assistant","content":"","tool_calls":"[{\"type\":\"function\",\"function\":{\"name\":\"search_attractions\",\"arguments\":{\"city\":\"北京\"}}}]"},{"role":"tool","content":"[{\"id\":\"P001\",\"price_cents\":6000}]"},{"role":"assistant","content":"已查询候选景点。"}]}
```

上述缩写只用于说明序列化，不能直接作为完整规划训练样本。真实完整样本必须包含可执行工具参数（类别、预算等按 schema 需要）、所有真实工具响应及最终答案。

必须验证：chat template 渲染后无重复标签；assistant 工具调用和最终回答参与监督；system/user/tool/padding 不应参与 loss（检查 labels 和 shift，而非只看训练 loss）；完整多轮样本在 `max_seq_len` 下未截断关键调用和最终回答。统计实际 token 长度 P50/P95/P99、截断率及异常样本，优先压缩工具 schema/返回条数，再调长度。关闭或固定 `open_thinking`，训练和推理使用一致协议；不要求生成长 CoT。原生 loader 有固定长度 padding，训练预算应按实际计算 token 而非只按文本 token 估算。

## 6. SFT 训练计划（AutoDL）

### 6.1 本地先验验证

在 Mac 使用独立 Python venv，检查 Python、torch、transformers、datasets 版本及 MPS 可用性。锁定 MiniMind revision；下载相匹配的官方 `full_sft_768.pth` 与 tokenizer/config，先 CPU FP32 加载并完成短输出和 tool-call 解析，再试 MPS；MPS 不兼容时继续 CPU。不要在 Mac 安装 CUDA、Slime、Megatron 等训练基础设施。CPU 和 MPS 性能、峰值内存需实际记录。

### 6.2 云端训练

先做 100 条 smoke train，检查损失下降趋势、无 NaN/OOM、权重可加载、验证集至少能评估。再正式从相同官方 SFT 权重出发，全参数领域 SFT。初始建议：Dense、hidden size 768、8 layers（核对 checkpoint/config）、1–3 epochs、LR 1e-5 至 3e-5（从 1e-5 开始）、batch 8/16、BF16（支持时）、max_seq_len 768 起步（根据实测完整样本长度调整至 1024/更合适值）。固定 seed；保存每个关键 epoch 的独立可评估权重与恢复 checkpoint，不仅覆盖最终文件。

当前 `trainer/train_full_sft.py` 已核对支持 `--from_weight`、`--save_weight`、`--data_path`、`--epochs`、`--max_seq_len` 等参数，默认 `--from_weight pretrain`，**因此必须显式传 `--from_weight full_sft`**。以下是候选命令；先核对 `init_model()` 的权重路径、锁定版本的 `--help` 和数据位置，确认官方 checkpoint 在正确目录。不要自动执行大规模任务。

```bash
# 在已锁定的 MiniMind 源码根目录执行；把路径换成真实路径
cd trainer
python train_full_sft.py \
  --from_weight full_sft \
  --save_weight travel_sft_smoke \
  --data_path /absolute/path/to/sft_smoke.jsonl \
  --hidden_size 768 --num_hidden_layers 8 --use_moe 0 \
  --epochs 1 --batch_size 8 --learning_rate 1e-5 \
  --max_seq_len 768 --dtype bfloat16 --seed 42 \
  --log_interval 1 --save_interval 10
```

正式训练更换 `--save_weight travel_sft`、正式数据路径，按 val 结果选择 1–3 epochs 等参数。原版训练脚本按 `save_interval` 或 epoch 末保存同名 `out/<save_weight>_768.pth`，并另存恢复状态；Codex 须实现版本化备份，必要时增加 val callback/独立 eval 脚本（只改必要代码）。不要覆盖官方 `full_sft_768.pth`。记录完整配置、Git commit、seed、样本数、计算 token 数、每步耗时、峰值显存、训练日志、实际 GPU 用量及账单。

### 6.3 成本控制

初始预算建议人民币 20–30 元（包括调试、少量重复训练及批量评估；不是实际报价或保证）。先获取 AutoDL 当前计费，再用 smoke 的 step time/吞吐外推正式训练；设置人工成本上限。无需租 96GB 卡，无需教师 API 或独立 reward model。如果效果不佳，优先改数据和缩小任务，再考虑其他超参；不默认增加 RL。

### 6.4 权重保存是强制验收项

每次成功训练后立即将推理权重、模型配置、tokenizer、上游 revision、训练配置、可恢复 checkpoint、日志复制到持久化存储并下载到 Mac；生成 SHA256，核验大小与可加载性。释放/重置 AutoDL 实例之前必须确认备份。发布至 HF/ModelScope 需用户授权，确保链接可访问；不发布凭据、未经许可的数据或包含敏感内容的训练恢复状态。模型仓库至少提供权重、模型配置/兼容代码版本、tokenizer、模型卡和加载示例；若需要 Transformers 格式，验证上游转换脚本，保留原始 `.pth`。推理权重、训练恢复状态及大数据不得打入课程 ZIP。

## 7. Evaluation：不做 RL 也要有可信对照实验

### 7.1 优先实验矩阵

| ID | 模型/配置 | 目的 |
|---|---|---|
| E0 | 确定性专家 solver | 检查环境可解性；提供非 LLM 参考上界，不作为自训模型效果 |
| E1 | 官方 MiniMind full_sft | 相同工具、prompt 与控制器下的真实基线 |
| E2 | 自训 Travel-SFT | 核心领域 SFT 效果 |
| E3 | E2 + 明确的推理阶段验证/修复机制 | 系统增强，单独报告，不归因于 SFT |
| E4（可选） | 官方 Agent 权重 | 若权重可获取且接口兼容，作为额外基线；无需训练 |
| E5（可选） | 等量单轮/普通问答 SFT vs 多轮工具轨迹 SFT | 数据设计消融；同起点、同预算、同样本/尽量同 token 数 |

优先保证 E0–E3；E5 或 500/2,000/5,000 样本量消融二选一，时间不足则不做。E3 若使用 solver 自动改路线，明确区分“模型原始计划”和“系统修复后计划”。保留相同解码配置（greedy 或固定 seed）、工具环境、最大调用数、token budget 及任务。Val 用于模型选择，Test 在方案冻结后统一跑；记录版本。不得用 test 的标签作为推理输入。

### 7.2 指标与结果

- Primary: Task Success Rate = 满足全部硬约束且产生有效终止结果的任务数 / 所有任务数；无可行解的任务单独报告正确拒绝/澄清率。避免将无法生成计划的失败排除在分母外。
- Tool JSON validity、工具名合法率、关键参数正确率/可执行率（多种合法工具序列均可成功，不强制逐 token 匹配专家）；未知景点 ID 率、重复调用率、超时率。
- Budget satisfaction、时间可行率、偏好覆盖率、必访覆盖率（若启用）；对失败任务与成功生成子集分别报告必要指标并注明分母。
- 平均/中位/P95 本地延迟、调用次数、生成 token 数；CPU/MPS 使用同硬件、同输入和预热规则进行独立测速。
- 可行任务与不可行任务分开；按任务复杂度、未见模板、偏好类别分层，统计真实错误类型。报告绝对样本数和百分比；如时间允许用配对 bootstrap 计算成功率差值区间。

结果输出 `results/metrics.json`、`results/per_task.jsonl`、`results/summary.csv`、训练曲线和失败案例。基线和自训模型实际输出均存档，保留原始 tool calls/response，标明模型权重哈希。不要编造“训练后一定提升”的结论。用小验证集选择模型；若无明显提升，报告原因与可观察行为，仍完成可演示的真实 SFT 版本。

## 8. 本地应用与 Demo

架构：Vue/Vite 前端 <-> FastAPI Agent Controller <-> 原生 PyTorch Model Adapter + Tool Executor <-> SQLite。所有核心逻辑共享，不让前端生成假的工具轨迹。建议 API：`GET /api/health`、`GET /api/models`、`POST /api/plan`（或 SSE 事件流）、`POST /api/compare`、`GET /api/metrics`、`GET /api/dataset/stats`。SSE 事件如 `tool_call`、`tool_result`、`validation`、`final`、`error`，不必在 MVP 阶段做 token 流。限制输入长度、并发和最大推理步数；模型按需加载并缓存，避免每次重新加载，比较模型时可顺序执行。

四个页面按优先级：

1. **Travel Planner（必需）**：自然语言输入/示例任务、模型选择、实际工具调用轨迹、地图、按时间排序的行程卡片、费用分解、预算和时间约束检查、无解/错误状态。支持重新规划。真实输出可能失败，需展示，而不是伪装成功。
2. **Model Arena（必需）**：同一输入下官方基线与自训模型并排比较，显示真正的计划、校验指标、耗时、实际工具调用；可使用已保存的评估结果作离线回放，但清楚标注 replay 与 live。至少一个可现场运行的成功示例，并演示真实失败/修复情形（若有）。
3. **Dataset Explorer（必需，可合并为 Analytics 标签页）**：城市/类别/预算区间/任务复杂度、token 长度分布、训练验证测试样本量、工具调用分布、数据来源/清洗记录。
4. **Training Analytics（必需，可合并）**：真实训练 loss、基线/自训成功率及各类约束指标、失败类型、模型大小与推理延迟，附数据来源与实验 ID。

UI 以英文为主（中文输入可用），确保录制时清晰易懂；无需复杂登录、支付、真实地图导航等。可用一个 Streamlit 应用保底，但尽可能保留地图/时间轴/模型对照和分析。不得依赖在线 LLM API。若网络不可用，应依旧能使用已下载权重与固定数据完成本地 Demo。

## 9. 建议仓库组织

```text
MiniMind-Travel/
├── PROJECT_SPEC.md
├── README.md
├── docs/
│   ├── SOURCE_AUDIT.md
│   ├── PROGRESS.md
│   ├── EXPERIMENTS.md
│   ├── DEPLOYMENT.md
│   └── report_outline.md
├── source_code/
│   ├── configs/                  # model/data/train/eval configs
│   ├── data_pipeline/            # download/clean/split/generate/convert
│   ├── environment/              # schema, tools, solver, validator
│   ├── training/                 # thin wrappers/patches to pinned MiniMind
│   ├── evaluation/               # baselines, batch runner, metrics
│   ├── visualization/            # EDA & experiment plotting
│   └── tests/
├── application/
│   ├── backend/                   # FastAPI + shared environment/inference
│   ├── frontend/                  # Vue + Vite
│   ├── MODEL_LINKS.md
│   └── README.md                  # Mac launch instructions
├── data/                         # raw/clean/splits, large files ignored
├── models/                       # checkpoints ignored; local only
├── results/                      # metrics + permitted compact artifacts
└── .gitignore
```

以工作区现有结构为准，不强制移动已有文件。上游 MiniMind 代码可固定 commit 的 submodule 或 vendor（保留许可及归属，提交包应能按 README 获取完整依赖；若 vendor 则记录 patch）。训练和应用共同使用一套 validator/工具实现，避免复制后行为漂移。依赖分离 Mac inference 和 Linux training。提供 `make` 或脚本封装常用任务，命令应真实可复现。报告/数据若包含个人信息或许可证限制，不公开传播。

## 10. 实施阶段与验收门槛

| 阶段 | 建议日期 | 交付物 / Go-No-Go |
|---|---|---|
| P0 核验 | 12/4–5 | Git/revision、数据/许可证审计、Mac CPU 推理成功、实际 tool template 示例、环境清单；不得先租卡 |
| P1 环境与数据 | 12/5–7 | 可复现 SQLite、3 个工具、独立 solver/validator、100 条数据、split 及 token/mask 单元测试；专家行程能通过验证 |
| P2 Smoke SFT | 12/8 | AutoDL 小样本训练成功、loss/log、checkpoint 回传 Mac 并加载、val 试跑；失败先修格式/任务难度 |
| P3 正式 SFT | 12/9–10 | 2,000–5,000 训练样本（依据 smoke）、1–3 epochs、版本化权重、val 选模、备份及费用记录 |
| P4 评估 | 12/10–12 | 锁定模型，独立 test 对照、真实 metrics、失败分析、图表 |
| P5 Web 应用 | 12/7–13 可并行 | 先 Planner+Arena，随后分析页；Mac 无远程 GPU、无外部付费 API 跑通端到端 |
| P6 验收/报告 | 12/14–15 | 干净环境安装/启动测试、实际截图、模型下载链接、完整报告草稿与来源 |
| P7 提交准备 | 12/16 | 录制视频、生成 ZIP、VeriGuide、校验三类提交物 |
| 截止 | 12/17 | Blackboard 实际截止时刻需用户确认，预留时间 |

建议阶段门槛：环境单元测试通过；数据无跨 split 泄漏；完整工具轨迹可解析并正确监督；训练权重真实可加载；最终模型可在 Mac 上完成部分有代表性的实际任务。不要将任意预估准确率设成已经达成的承诺。若小模型表现差，按顺序降级：减少工具/候选数量、缩短 schema 和响应、限制为单城市一日、增加高质量错误修复数据、改进 SFT 配比或增加适量训练；保持不做 RL。若日期紧张先放弃可选消融、多城市、复杂前端，保住核心提交。

## 11. 课程交付约束（依据用户上传原始 PDF）

来源：`IERG4320-IEMS5726A_2026-27_ProjectInstructions.pdf`，第2–8、12–13页。截止 Thursday Dec 17, 2026；课程项目占总成绩 20%，未提交将直接导致课程不及格。最多2人一组，单人工作量要求相同。组队登记需在最后一堂课前完成。

| 评分模块 | 比例 | 本项目证据 |
|---|---:|---|
| Problem Definition | 10% | 轻量、可本地运行的约束旅行规划；研究问题和范围 |
| Data Collection / Preprocessing / Representation | 15% | 数据审计、清洗、任务合成、数据格式、split、token 分布 |
| Data Modeling | 15% | 官方起点、真实 SFT、基线对照、验证集选模、独立测试 |
| Data Visualization | 15% | 数据 EDA、训练曲线、实验对比、地图/行程/预算 |
| System Architecture | 10% | 架构图、部署流程、Agent 工具执行 |
| UI/UX | 5% | Planner、Arena、分析页、失败交互 |
| Challenges | 10% | 真实解决的技术难点（最多4点） |
| Demo video | 10% | 真实应用演示 |
| Source code and Report | 10% | 按要求提交 |

提交三项：

1. **Source code ZIP/RAR**：必须有 `source_code/`（全部数据科学流程代码）和 `application/`（部署代码与训练模型链接）。不得把训练模型权重和 Demo 视频塞进压缩包。附复现 README、固定依赖及下载脚本；对外部模型/数据保留链接及许可说明。
2. **Short report PDF**：Problem Definition；Data Science Pipeline（含截图和主要挑战）；System Architecture and UI/UX（图示）；Challenges（最多4点）；References（第三方库/项目/数据来源）；Signed VeriGuide Receipt。
3. **MP4/M4A demo ≤10 min**：`GroupX.mp4` 或 `GroupX.m4a`（如 Group01.mp4），实际演示必须占视频一半以上，不做纯报告幻灯片讲解。建议约 8–9 分钟：问题 45秒；pipeline 1分钟；实机 Planner/Arena/数据和模型可视化约5–6分钟；Challenges/结论约1分钟。

VeriGuide：仅一位成员提交一次报告，不重交，assignment 1，只需一位成员签 receipt。原说明链接：https://veriguide1.cse.cuhk.edu.hk/portal/plagiarism_detection/login.jsp 。课程 PDF 第3页说 Blackboard > Content > Course Project，第7页指出 ZIP 提交入口为 Assessments；实际入口和准确截止时刻请在 Blackboard 确认。不要自行假设具体组号或代用户提交。引用开源贡献，说明本项目的原创工作，核对课程关于使用 AI/Codex 的具体要求（PDF 未明确该政策）。

## 12. Codex 立即执行的第一批任务（只到 P0/P1 起步）

- 查看工作区，不覆盖现有项目；创建/更新 `docs/PROGRESS.md`、`docs/SOURCE_AUDIT.md`；列出实际发现和阻塞。
- 核对 MiniMind commit、官方 `full_sft_768.pth`、tokenizer/config、训练 script flags、license；确认 Mac 环境并完成 CPU 短推理，再试 MPS，记录命令与输出。
- 查看 ChinaTravel 实际下载内容、数据 schema、许可、坐标/价格/开放时间完整性；选择一个城市并给出理由；检查 Agent-STAR 可参考脚本，不复制全部框架。
- 实现最小数据库 schema、三工具、独立 validator、专家 solver 及单元测试；用少量真实/明确标为模拟的记录演示端到端工具调用。
- 实现首批 100 条 SFT 数据转换、split 校验和 tokenizer/label mask 测试；输出一条原始样本、一条渲染 prompt、统计报告。完成前不租卡。
- 输出阶段总结：真实运行结果、待解决问题、下一阶段明确命令、预计 GPU 用量依据与备份方案。进入 AutoDL 计费操作需用户授权。

**Definition of Done（最终）**：至少一个自己 SFT 得到且能独立加载的模型 checkpoint；公开或课程可访问的模型下载链接；可复现数据流水线；真实独立测试与基线结果；Mac 本地运行的地图/行程/工具记录/模型对比应用；合规的 ZIP、PDF 和演示视频。没有 RL、没有从零预训练，没有假数据冒充真实实验。
