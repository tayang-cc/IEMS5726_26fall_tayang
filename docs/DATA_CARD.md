# P1 数据与工具环境说明

**当前正式数据的完整图文说明见 [DATA_EDA.md](DATA_EDA.md)**：清洗335→247→182→100、来源/构造区分、逐字段转换、formal-v1分布、7组可复现图与实际token/label例子。下文保留P1 smoke的历史数量；正式2000/200/200数据见末节与新EDA，不能混用。

版本：beijing-100-v1 / smoke-tools-v1；seed42。2026-12-04 本机实测，P1验收通过。这里的数量/校验结果是数据工程记录，**不是模型任务成功率或SFT效果**。

## 来源与转换

主源[ChinaTravel-Sandbox](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox/tree/885c7dad143bf040238ddca263f4788d582ee0f4)，revision `885c7dad143bf040238ddca263f4788d582ee0f4`，release2026.08.2，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。原始中文ZIP及官方成员哈希保留在data/raw/chinatravel。北京原始335条，中央范围247条，映射至文化/自然/艺术后182条候选。

以“票价是否为零+原始类别”分桶，桶内按原始ID排序，轮流取到配额；不根据训练/测试结果挑POI。最终文化55、自然32、艺术13，共100条。选择/排除原因覆盖全部335行，见results/p1/snapshot_manifest.json。稳定ID为BJ+四位原始整数ID。

- 价格：Decimal将人民币元精确转整数分币；缺失保持缺失，不补零。
- 停留：原始最短建议小时×60后向上取整为分钟，范围30–180分钟；采用最短建议值，不宣称真实游玩时长。
- 时段：一天内HH:MM转分钟，允许24:00；不添加周闭馆/预约/节假日规则。
- 坐标：保留原始lat/lon，不伪造CRS；source_updated_at保持null；逐行保存source_revision/member/row/source_record。
- 100条中68条票价为0，标记snapshot_zero_unverified；其余32条也标快照未实时核实。票价范围0–698元，包括上游故宫等零价，**不能据此宣传当前免费**。

SQLite：data/processed/beijing-100-v1/travel.sqlite，cities/attractions/travel_times/metadata。只读加载为共享不可变快照。逻辑内容SHA256 `41ac71ff377f8d94ad5dfe286ece09ea555992f0c113e6728c1d705f0712387c`；SQLite3.53.1下两次重建的文件字节也完全相同。跨SQLite版本优先核对逻辑内容与原始文件哈希。

## 交通与约束边界

9900条有向景点间估算边（不含自身）。球面距离取整米，30km/h，加5分钟缓冲；费用为12元固定项+每公里2元向上取整至分。参数是项目情境假设，**不是实际打车计费、道路距离或交通时长**。记录is_estimated/policy_version。没有餐饮/酒店/到首景点或末景点返程成本。

任务为北京、单人一日、2–4个景点，指定时段/总预算，文化/自然/艺术软偏好；已支持必访/排除ID。原始TaskSpec冻结，create_itinerary必须回传原预算/时段，不能提高预算/延后截止时间绕过。模型选择的ID/顺序不会被工具自动替换。

solver只在离线采样和专家演示中枚举声明的最多8个候选（当前一般5个），按偏好覆盖、费用、结束时刻、ID排序。runtime工具不导入solver。独立validator重新从SQLite核算时间、费用和硬约束，接受多个合法顺序。

无解样本只使用全局必要下界证书：最少景点数对应的最低票价/停留加最低交通费用/时长。有限候选集未找到答案不等于全局无解。3个可行候选构造被丢弃：必访德云社剧场票价698元，而这轮采样上限约500–502元；没有将这些失败冒充无解标签。

## 三工具协议

所有金额参数/结果均为整数人民币分。

| 工具 | 参数 | 实际行为 |
|---|---|---|
| search_attractions | city，query可选，categories可选，max_price可选，limit≤5 | 名称完全匹配优先，再按ID稳定排序；query是字面子串检索。无max_price时可查看超预算必访点，以便解释失败；计划预算仍由create严格校验 |
| get_attraction | 1–5个唯一ids | 返回真实快照详情，包含坐标、价格、开闭门/停留；未知ID显式错误 |
| create_itinerary | 2–4个attraction_ids，start_time/end_time/budget | 只排用户选择顺序并独立校验；返回详细访问时段、交通、费用或结构化错误/可证明的全局下界 |

query是对规范参数“示意”的必要补充，仍为三工具；它让自然语言必访名称通过真实检索得到ID，避免训练时直接附送ID或凭空调用未观察到的ID。schema从同一个Pydantic模型生成，训练/执行共用。最多5次调用，参数/结果有长度上限；非法JSON、未知工具/ID、重复请求、超时/关闭会话均有错误码。没有eval、shell或模型SQL。

## Smoke数据、切分与隔离

| split | 原始任务 | Native SFT | 常规可行 | 含修复可行 | 可证明无解 | 实际使用组数 |
|---|---:|---:|---:|---:|---:|---:|
| train | 100 | 100 | 70 | 15 | 15 | 58 |
| val | 20 | 20 | 14 | 3 | 3 | 9 |
| test | 20 | **0** | 14 | 3 | 3 | 10 |

约束规范键、同必访景点的任务族、相同无序专家目标集合构成连通组，先按组切分，再产生语言表达和错误修复。train有8个表达模板；val/test各有2个独立模板。三对split之间，group/task/规范请求/原文/必访锚点/template/专家目标集合的交集全部为0；数据库POI共享是正常的环境输入，不声称整个城市未见。

所有当前任务都有一个以**名称表达**的必访点，需求不附送ID；2/3/4景点的train分布31/38/31。这是格式和工具行为smoke数据，正式阶段需增加无必访、排除、普通需求/工具子任务、更多表达和组合；不是最终2000+/150+/200+数据规模。原建议30/30/25/15比例未作为这100条的硬配额，本轮以完整真实轨迹为主。

流程：任务采样/可行性检查 → 连通组split → 自然语言模板 → 名称检索 → 候选检索 → get详情 → create校验 → final JSON。正常/无解4次调用，修复5次；修复为一次预算参数错误或未知ID后纠正。120条train/val共498个工具事件均重新执行后与保存响应逐项一致。102条可行轨迹独立校验通过，18条无解有下界证明；这些不是模型预测。20条test只保存请求与隔离oracle，17条参考计划/3条无解证明被独立检查，没有生成完整test工具轨迹或运行test模型推理。

路径data/splits/smoke-v1/下：tasks各split；native_sft仅train/val；metadata另存task_id/split/seed/generator_version/template/事件哈希；oracles/test单独存放。训练加载器不读task元数据或oracle。所有文件SHA256及生成清单见manifest.json。

## Token与监督实测

保持固定官方tokenizer、chat template和模型架构。FixedSFTDataset继承原生SFTDataset，固定保留模板空思考标签；不随机补system或删除标签。原始内容中的控制标签被拒绝；tool_calls/tools必须是原生JSON字符串，不能重复写入content。超过长度直接报错，禁止静默截断。

| split | P50 | P95 | P99 | 最大 | 非padding文本tokens | 监督tokens | 3072固定长度计算tokens/epoch |
|---|---:|---:|---:|---:|---:|---:|---:|
| train | 2456 | 2694.35 | 2725.36 | 2761 | 245890 | 36738 | 307200 |
| val | 2472.5 | 2703.2 | 2706.24 | 2707 | 49582 | 7388 | 61440 |

已压缩工具schema的title、限制候选/详情至最多5条、省去重复来源信息和冗长终答。完整三工具轨迹仍超2048，故本轮选择**3072**；768/1024/1536/2048均会截断全部train/val。工具schema本身755 tokens，train文本利用率约80.04%。不能靠丢掉最终调用/答案缩短。

120条逐token独立offset参考检查：assistant工具调用和终答监督，system/user/tool/padding/header不监督，EOS参与监督；固定预处理跨RNG一致。最长训练样本使用官方权重实际无梯度forward，模型loss与独立shifted CE相等（0.621837139）；**这是单样本协议兼容性检查，绝非val loss、训练收敛或效果提升**。

3072的CUDA训练显存/吞吐和小模型长上下文学习效果尚未验证；候选smoke配置先batch4、1epoch、LR1e-5，需P2实测再决定，不能从CPU推理外推费用。

## 验收与复现

```bash
make p1-data       # 固定源构建；已存在时验证，不覆盖冻结数据
make p1-verify     # 重建、498工具事件重放、隔离、120条mask、一次无梯度forward、39项测试
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
make demo-tools KIND=infeasible RUN_ID=my-demo
```

专家demo明确producer=offline_deterministic_expert_not_language_model；实际重新执行工具，不能冒充官方/自训模型效果。详细证据位于results/p1。原数据、清洗库、全量smoke数据保留本地并忽略Git；代码、配置、哈希与允许分发的紧凑例子入仓库。所有公开衍生内容需保留ChinaTravel署名、许可/revision与变更说明，当前没有发布任何模型/数据。

## 后续正式数据formal-v1（2026-12-04）

用户要求直接正式训练，新增2000 train、200 val、200隔离test请求，种子42。每split按70%常规/15%修复/15%可证明无解分配；train包含400条无必访点的普通需求、679条含明确排除点的需求。当前无必访需求属于常规样本，修复/无解仍以带必访点的请求为主，这是本轮分布局限。

基于同一北京100POI快照、原三工具和独立solver/validator，先采样不同有效预算/时段/偏好/数量/必访与排除约束，再生成不同语言组合和修复轨迹，没有用同任务改写凑2000条。按必访锚点、相同专家目标集合及规范化任务分组；初始smoke的heldout锚点和目标集合继续受保护。formal train与初始val/test这两类重叠均为0；正式train/val/test的group/task/request/utterance/anchor/template/target_set重叠均为0。

所有train/val的8690工具事件重放一致；1870条可行轨迹、330条无解证明独立检查。test仅有170条参考计划和30条证明用于数据一致性，未生成test SFT或运行模型test。全量重新生成的manifest及所有文件逐字节一致。

2200条独立mask/固定预处理检查通过，最长2781 tokens，继续使用3072且关键截断0。train文本4,859,584、监督709,845、每epoch固定计算6,144,000 tokens；val文本487,574、监督71,038、每轮固定计算614,400。train P50/P95/P99为2410/2668.1/2747。最长样本官方权重无梯度shift兼容性检查相等0.6512290835，不能当模型效果。

冻结manifest SHA256：`3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05`。生成器`source_code/data_pipeline/generate_formal.py`；复建时用新--output目录避免覆盖，验证器显式expected_counts={train:2000,val:200,test:200}。实际证据在results/p3_formal，正式训练配置sft_formal_v1.json；许可证/源零价/坐标与估算交通的限制同前。
