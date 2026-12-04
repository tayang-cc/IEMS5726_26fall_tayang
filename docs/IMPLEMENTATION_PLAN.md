# 实施计划与阶段验收

更新：2026-12-05（Asia/Shanghai）。依据：完整PROJECT_SPEC.md和课程13页PDF；实际技术事实见SOURCE_AUDIT.md。P0、P1及P2本地准备已验收；用户取消独立GPU smoke后P3正式SFT/回传/Mac验证技术PASS，P4完整评测与P5本地Demo也已验收。最终账单待补；P6/P7报告、模型链接、视频和提交尚待完成。下文保留原阶段安排，并标注实际调整。

## 1. 目标与边界

唯一训练路线：固定官方MiniMind-3 Dense full_sft_768.pth → 全参数领域SFT → Mac CPU FP32推理。无Pretrain、tokenizer训练、任何RL/奖励模型/偏好优化。约64M架构、词表、chat template不改。用户已自行启动AutoDL并授权正式SFT（1.88元/小时、明确不设预算上限），随后已关闭实例；发布模型/数据和远端推送仍未获授权。

MVP为北京、约100个景点、一人一日、2–4景点；硬约束城市/预算/起止时间，稳定后增加必访/排除；偏好文化/自然/艺术。费用只含门票与离线交通估算，不含餐饮/酒店。数据为2026.08.2发布快照，缺逐POI实时更新时间。地图用点/线示意，有本地无瓦片保底。无需实时导航、外部LLM API、登录或支付。

## 2. 架构和职责

```mermaid
flowchart LR
    UI[Vue Planner / Arena / Analytics] --> API[FastAPI Controller]
    API --> LLM[MiniMind CPU FP32]
    LLM --> PARSE[Native tool-call parser]
    PARSE --> EXEC[Typed tool executor]
    EXEC --> DB[(SQLite snapshot)]
    EXEC --> CHECK[Constraint validator]
    EXEC --> EVENTS[Actual events / results]
    EVENTS --> API
    EXPERT[Offline expert solver] --> TRAIN[SFT trajectories]
    CHECK --> TRAIN
    TRAIN --> CLOUD[AutoDL SFT after authorization]
    CLOUD --> CKPT[Versioned checkpoints + hashes]
    CKPT --> LLM
```

模型选择工具、参数、候选ID/顺序并处理工具错误。执行器只查数、计算、校验。create_itinerary不替换模型选择，不接受更高预算来覆盖原始用户约束。solver仅用于离线数据生成及E0；E3若加入修复单独显示/评估。所有数据生成、训练评估和应用共享schema、工具与validator；solver与validator各自实现约束逻辑，避免用同一个函数自证正确。

## 3. 代码目录

已有数据/环境/训练/评测、原生模型适配及测试；application已实现并通过真实本地HTTP、模型与浏览器验收。下图保留各模块职责；P4/P5实际证据见results/p4_test/test-001与results/p5_app，未来课程交付不能因目录存在标完成。

```text
light-travel/
├── PROJECT_SPEC.md + 课程原始PDF
├── README.md / Makefile / requirements-mac.in / requirements-mac.lock
├── THIRD_PARTY_NOTICES.md
├── docs/
│   ├── SOURCE_AUDIT.md / PROGRESS.md / IMPLEMENTATION_PLAN.md
│   ├── EXPERIMENTS.md          # P2起逐次追加
│   ├── DEPLOYMENT.md           # P5实际安装/启动/离线验证
│   └── report_outline.md      # P6报告与证据索引
├── source_code/
│   ├── configs/               # 固定模型、sources.lock；后续data/train/eval配置
│   ├── scripts/               # P0下载、审计、环境、推理、协议、验收CLI
│   ├── vendor/minimind/       # 精确上游文件 + Apache LICENSE
│   ├── inference/             # 原生协议；P1模型适配，P5控制器调用
│   ├── data_pipeline/         # P1清洗、任务采样、group split、轨迹转换
│   ├── environment/           # P1schema、SQLite、三工具、solver、validator
│   ├── training/              # P1固定预处理；P2 SFT薄包装与备份
│   ├── evaluation/            # P1锁任务；P4 runner/指标/分层分析
│   ├── visualization/         # 数据EDA、训练与评估真实图表
│   └── tests/                 # 边界、安全、split、mask、跨模块集成
├── application/
│   ├── backend/               # P5 FastAPI
│   ├── frontend/              # P5 Vue3/Vite/TS；Streamlit保底
│   ├── MODEL_LINKS.md          # 官方链接与未来自训权重；不填虚假URL
│   └── README.md
├── data/raw/                  # 已下载上游，只读/忽略Git
├── data/processed/ + splits/  # P1生成/忽略Git
├── models/official/           # 已核验基线；忽略Git
├── models/travel/             # P2关键权重、恢复状态、tokenizer/config；忽略Git
├── results/p0/                # 已运行的审计证据；入Git
├── results/<run_id>/          # P2–P4真实实验记录
└── .venv/ .cache/ tmp/ third_party/  # 本机依赖/审计缓存，不进课程ZIP
```

Mac推理/数据依赖已有锁文件。Linux训练依赖在P2单独锁定，按真实CUDA/驱动选择PyTorch；不照搬Mac wheel或安装整套Agent-STAR依赖。

## 4. P0验收与复现入口

当前可执行，无GPU、无训练：

```bash
# 项目根目录；已有 .venv 时直接使用
make p0-verify
make protocol-check
# 新的推理记录必须使用新run id，旧结果不覆盖
make smoke-cpu RUN_ID=local-check-01
```

干净环境安装和下载命令在README。download脚本仅取固定revision和必要权重/小数据；32个资产全量SHA256检查，LFS另比官方SHA256。证据在results/p0；acceptance.json是P0通过记录，不是P1或效果验收。

## 5. P1：环境与首批数据（12/4已验收通过）

下面为已落实的原计划与验收要求；初始采用100 train/20 val/20初始test、4–5次调用、3072长度，详情见DATA_CARD.md。正式formal-v1随后扩展到2000/200/200，加入普通/排除需求，仍保留全部原始heldout保护。

1. 读取raw ZIP，不修改原件；北京中央候选池247条，固定seed42/类别配额/原始ID排序选约100条。保存完整selection manifest、原始行号、字段变更/舍弃原因。先检查自然类覆盖及空间距离，再冻结子集版本。
2. SQLite表cities/attractions/travel_times，来源指向固定revision+ZIP成员+source_id；price使用Decimal元→整数分币，停留小时→整数分钟。缺失值保留null/invalid状态。类别映射、停留选择、估算交通参数各有版本。SQLite生成应重复运行得到相同内容哈希。
3. 三个工具：search_attractions(city,categories,max_price,limit)、get_attraction(ids)、create_itinerary(attraction_ids,start_time,end_time,budget)。输入Pydantic校验；排序稳定、候选最多5、调用最多5、重复/未知ID/JSON/超时均显式错误。预算/时间的最终权威是session原始请求。
4. solver在小候选池枚举2–4景点及顺序，按开门/等待/停留/关门/交通/预算过滤，偏好覆盖排序；无解要有确实无解的依据，不能把搜索没找到等同于数学无解。validator重新计算硬约束，允许多个可行顺序。
5. 先构造规范化task key并按组切分，再生成语言改写；保留未见模板/约束组合。元数据task_id/split/seed/generator_version与native JSONL分开。测试任务/答案/改写不跨split。
6. 生成100条**训练用**smoke记录，另有小型val任务；未来正式2000起步、val150–200、test200–300。不以复制同一任务改写凑样本；比例30/30/25/15只作初始配置，不声称已生成。
7. 每条轨迹使用实际工具执行器返回，最终结果经独立validator；加入非法参数/超预算/不可行后的明确修复或拒绝。不会用已知测试答案喂给模型。
8. 包装原生loader，固定保留空思考标签；不改tokenizer/template。记录长度P50/P95/P99、监督token数、计算token数、截断率，拒绝截断关键调用/终答的样本。先压缩schema与候选，再决定768/1024/其他seq_len。

P1测试必须覆盖：预算恰好边界/超1分、时间恰好边界/超1分钟、等待开门/关门前不足停留、未知/重复ID、空候选、跨城、缺失价格、实际0价格、非法标签/JSON、模型提高budget绕过、不同可行顺序、无解证明、按组split无泄漏、原生tool_calls无重复与所有角色mask/shift。

**P1 Go/No-Go**：可复现SQLite、三工具+solver/独立validator通过集成测试；100条实际轨迹且原始/渲染/统计可追溯；split无泄漏、关键输出无截断、固定协议/mask正确。未满足不得租卡训练。下一工作优先实现schema/清洗与工具，不提前做复杂前端。

## 6. P2：AutoDL Smoke SFT（原计划，独立GPU smoke按用户要求跳过）

以下保留原方案。用户后续明确“不用管预算”“不用smoke test，检查一下没问题直接开始训练”，只替代本轮smoke/预算上限门槛；实际正式训练前的环境、源码、数据、mask和CUDA前向检查均通过。执行记录见DIRECT_FORMAL_SFT.md，不将独立smoke标成通过。

- 授权前仅准备训练代码、数据、锁文件、打包清单与命令；不启动实例。获得实时卡价和用户成本上限，才进入计费。
- 单卡3090 24GB优先；真实检查BF16支持，不支持则FP16+scaler。起点必须strict-load已知SHA的官方full_sft，全部参数可更新；禁止none/pretrain/其他RL权重。
- 100样本、1epoch、初始候选batch4、LR1e-5、seed42；P1实测需max_seq_len3072，显存/吞吐待GPU验证，log每步。只做smoke，检查loss趋势、无NaN/OOM、权重保存、可恢复状态、val可评估。一次无下降不编造“已收敛”，先检查数据/超参。
- 上游从trainer目录读../out，与输出--save_dir不同。薄包装显式区分base checkpoint、run output和resume path，并在开始训练前打印/保存哈希、配置、代码revision、训练参数量。不能靠strict=False静默加载。
- 保存epoch/step不可覆盖版本；epoch末和关键步骤保存推理FP16、完整精度恢复状态/optimizer/scaler/RNG、config/tokenizer、训练配置/日志/校验值。独立val回调/脚本选择后续候选。
- 成功后先持久化、下载Mac、SHA256比对、实际加载并val试跑，再考虑释放实例。

12/4已实现并通过本地准备验收：受限训练入口、Linux带哈希锁、版本化保存/指针恢复、完整备份和Mac验证入口、可审核上传包。`make p2-preflight`、`make p2-tests`、`make p2-bundle`、`make p2-verify`均为本地准备命令；已执行记录在EXPERIMENTS.md。CUDA训练/备份回传示例在AUTODL_SMOKE.md，仍未执行。59项本地回归与包内20项测试不能替代实际GPU验收。

**Go/No-Go**：可加载smoke权重+日志+可恢复checkpoint均回传、校验通过；val跑通；耗时/显存/费用记录完整；后续成本外推在上限内。只在这些证据成立后P3。

## 7. P3：正式SFT与备份（12/5技术验收PASS）

本轮2000/200 formal-v1、2epochs、1000有效更新已完成。GPU val选epoch2，4个推理/恢复版本及80源文件全量回传校验，Mac200条val NLL=0.019188；详见MODEL_CARD_FORMAL_001.md和results/p3_formal/acceptance.json。最终云账单待补。未自动扩大样本/epochs或追加其他训练。

从同一官方起点重新做2000条起步、1–3epoch全参数SFT；根据val选epoch与配置，不用test调参。稳定后才考虑5000，消融与样本量扩展二选一且可取消。不额外增加LoRA/RL路线。

名义固定长度计算输入token为N×epochs×seq_len；本轮实测正式轨迹最长2781，采用3072，2000×2×3072=12,288,000已由实际训练计数确认。另有9,719,168非padding文本token、1,419,690监督token。未来新数据仍需重新检查长度，不能沿用会截断的768/1024假设；step/优化器更新数考虑最后不足batch与梯度累积。

成本由smoke实测step time×预计step数外推，并加加载/验证/备份余量，再乘实际卡价。20–30元仅规范中的初始预算建议，不是报价/保证；CPU推理速度不能推导GPU训练吞吐。没有足够依据时不启动长任务。

强制归档：`models/travel/<run_id>/epochXX_stepYYYY/`下weights、resume、模型config、tokenizer、source lock、train config、SHA256；`results/<run_id>/`下stdout/逐步loss、val、step时间、峰值显存、GPU起止时间/账单。断点不能只覆盖last。发布用推理权重与恢复状态分开，课程ZIP不含二者。

## 8. P4：独立评估（已于12/5完成）

真实200任务×4模式、800输出、2780事件重放已完成。E2可行49/170、拒绝23/30；E3仅提高拒绝至26/30。技术验收PASS不代表高成功率；原计划要求及实际限制详见EVALUATION.md。

冻结环境、prompt、控制器、工具预算/最大5调用、总token预算、greedy/seed与模型后统一跑锁定test。E0专家、E1官方、E2自训、E3推理修复；E3明确标注模型原计划/系统修复后结果。E4/E5可取消，优先E0–E3。

可行任务成功率分母包含全部该类任务（包括超时/无法出计划）；不可行任务另报正确拒绝/澄清率，不能靠全部拒绝提高主结果。指标有JSON/工具/关键参数有效率、未知ID/重复/超时、预算/时间/偏好/必访约束、调用数/token数/平均中位P95本地延迟；每项注明绝对数、分母、失败处理。按复杂度、模板、偏好分层，保留失败原始输出。

落盘metrics.json/per_task.jsonl/summary.csv与真实图表；每条关联run/task/split/权重哈希/工具事件。Test一次冻结比较，val负责模型选择；效果不提升也如实报告。若时间允许配对bootstrap，不能编造误差条。

## 9. P5：本地Demo（已于12/5完成本地验收）

实际采用FastAPI/Vue/Vite/TypeScript、原生SVG离线示意地图和真实Matplotlib图表。
Planner/Live Compare/Replay Arena/合并Analytics、1440px桌面/390px手机、现场成功
与真实失败均已验证。原生SVG取代瓦片依赖，Matplotlib图表取代额外ECharts依赖；
不扩展导航精度或任务范围。具体安装与证据见DEPLOYMENT.md；以下保留原设计要求。

FastAPI+SQLite+同一模型适配器；Vue3/Vite/TypeScript，Leaflet地图、ECharts图表。英语UI、中文需求。模型缓存、请求串行/限并发，输入长度和推理步数限制；不加载在线LLM。优先GET health/models、POST plan/compare，再metrics/dataset stats；SSE只需事件流，非token流。

交付Planner、Arena、Dataset Explorer、Training Analytics（后两可合并）。展示实际工具事件、地图/时间轴/费用/约束、无解/失败/修复，live与replay明确区分。所有价格/时间标静态快照与估算，不宣称含餐饮。无网络仍用本地权重、数据库及无瓦片地图。

工期紧时使用Streamlit实现同等核心页面，不增添多城市、酒店、多日或订票。至少一个现场成功例和真实失败/修复例；模型输出差时缩候选/任务与改数据，不用solver伪装SFT效果。

## 10. P6–P7：课程交付（计划12/14–16）

P6：干净环境安装/端到端与离线启动检查；实际截图、架构图、数据EDA/训练/基线对比图、模型卡/加载说明。自训权重经用户授权发布到HF/ModelScope或课程可访问位置，并实际验证下载加载，不填空链接当完成。

P7：source_code/放完整数据科学代码，application/放部署与模型链接；ZIP/RAR不含模型、恢复状态或Demo视频。原始外部数据用许可/下载脚本，不无差别压缩.venv/cache/third_party。报告PDF包括问题、pipeline截图、架构/UI、最多4点挑战、References、签名VeriGuide receipt。视频GroupX.mp4/m4a≤10分钟，实际Demo超过一半。

课程评分对应：问题10%，数据15%，建模15%，可视化15%，架构10%，UI5%，挑战10%，视频10%，代码/报告10%；项目占课程20%。截止2026-12-17（周四），未给具体时刻。Blackboard页面入口描述Content与Assessments不同，准确时刻/组号/组队登记/AI使用规定待用户在课程系统核对；不代提交。VeriGuide仅一人提交一次assignment1，至少一人签收据，不能重交。

## 11. 阶段状态与降级顺序

P0、P1分别以results/p0、results/p1的acceptance.json为依据；P2本地准备另以results/p2_preparation/acceptance.json为依据，独立GPU smoke未执行。P3以results/p3_formal/acceptance.json为依据，技术PASS且完整账单待补；P4/P5分别以results/p4_test/test-001/acceptance.json与results/p5_app/acceptance.json为依据。P6/P7仍需真实成品和用户核对，不将提纲当成提交，也不把P3 token loss当规划成功率。

按顺序处理困难：减少候选/压缩工具输出、固定单城一日、缩小复杂约束、改善错误修复数据；时间紧先取消可选消融/复杂前端。保住真实SFT权重、独立评估、Mac Demo和课程三类交付。改变基座、引入其他训练路线或扩大任务核心范围需先确认。
