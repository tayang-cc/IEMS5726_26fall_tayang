# 数据从哪里来、如何处理、怎样表示

分析日期：2026-12-05（Asia/Shanghai）。对象是**实际用于 formal-001 的冻结数据**：`beijing-100-v1` + `formal-v1`，seed 42。本次是训练后的描述性整理，没有重新采样、训练、选模或修改独立 test。统计、逐行表、训练例子与图的输入哈希均保存于 [eda-001](../results/data_eda/eda-001/summary.json)。

本文可直接作为课程报告中 Data Collection / Preprocessing / Representation 与数据 EDA 部分的材料。正式报告、视频和提交包仍需另行完成；这里不预先承诺评分。

## 1. 四类数据分别从哪里来

| 数据 | 实际来源 | 本项目做了什么 | 不能怎样描述 |
|---|---|---|---|
| 景点名称、类别、坐标、票价、开闭门、建议停留 | ChinaTravel-Sandbox 已公开的静态中文 CSV | 固定版本，选择北京，记录源行并规范单位 | 不是本项目实地采集，也不保证实时票价/预约/闭馆规则 |
| 景点间交通 | 本项目根据源坐标和固定情境参数计算 | 为100个POI生成9,900条有向边 | 不是道路导航、实测路况或真实出租车收费 |
| 自然语言旅行需求 | 本项目的规则生成器与模板 | 采样有效约束，构造可行、修复、可证明无解的任务 | 不是2,400位真实游客的需求日志 |
| 多轮 SFT 轨迹 | 离线确定性专家选择动作，再实际执行本地三工具 | 保存真实响应与终答，仅为 train/val 生成 SFT 轨迹 | 不是人工对话、外部教师API生成结果，也不是模型推理成绩 |

MiniMind 提供官方 SFT 起点、原始 tokenizer 和模板；Agent-STAR 只参考数据合成/可行性检查思路，没有引入其数据、代码或权重。没有引入 MiniMind 通用训练集、Pretrain 或任何 RL。

![数据来源与转换流水线](../results/data_eda/eda-001/figures/01_data_lineage.png)

上游数据由 Jie-Jing Shao 等作者及 ChinaTravel contributors 提供，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，具体署名与变更说明见 [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md)。固定来源是 [ChinaTravel-Sandbox revision 885c7da…](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox/tree/885c7dad143bf040238ddca263f4788d582ee0f4)，release `2026.08.2`。本次分析只读已下载快照，没有重新联网抓取；更早的逐景点采集时间、坐标系与现实准确性未得到验证。

| 可追溯项目 | 实际值 |
|---|---|
| 原始压缩包 | `data/raw/chinatravel/ChinaTravel_sandbox_zh.zip` |
| ZIP SHA256 | `42d95ff7b8f96574d0ee972ca77599258e4854a219617868caeb462b79c715bd` |
| 北京成员路径 | `database/attractions/beijing/attractions.csv` |
| CSV成员SHA256 | `e1f384acd54303041d386c8abf119ae16674841cda079cb248ce3aa3fdd7eddf` |
| CSV大小 | 335条记录，10个字段；CSV第1行为表头 |
| 原始字段 | `id, name, type, lat, lon, opentime, endtime, price, recommendmintime, recommendmaxtime` |
| 正式任务manifest SHA256 | `3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05` |

## 2. 做了哪些清洗和选择

处理入口：[build_snapshot.py](../source_code/data_pipeline/build_snapshot.py)；规则：[data_v1.json](../source_code/configs/data_v1.json)。原CSV保持不变，335行都有保留/排除决定，不会只保存成功样本。

| 步骤 | 剩余条数 | 本步骤减少 | 原因 |
|---|---:|---:|---|
| 北京原始CSV | 335 | 0 | 读取固定成员，验证原始SHA256 |
| 限定中央地理范围 | 247 | 88 | 经度116.10–116.65、纬度39.75–40.10之外不在首版范围 |
| 映射至三类 | 182 | 65 | 只保留固定映射的文化、自然、艺术类别 |
| 固定配额选择 | 100 | 82 | 按“原始零价/正价 + 原始类别”分桶；桶内按源ID排序、轮流选择至配额 |

**这些减少主要是范围选择，不是235条脏数据。** 原335条的关键字段均无空白，没有无效行或重复源ID，也没有因重复名称删行。未填补票价、坐标或更新时间；未对价格做归一化、删掉高价尾部或按模型表现挑选POI。

![清洗保留与互斥排除原因](../results/data_eda/eda-001/figures/02_cleaning_decisions.png)

类别映射为：历史古迹、博物馆/纪念馆、人文景观、文化旅游区、红色景点、大学校园→culture；公园、自然风光、园林→nature；美术馆/艺术馆→art。范围内合格候选为文化137、自然32、艺术13；最终配额为55/32/13，因此82条未选候选均来自文化类。文化占比由合格池75.3%降至55%，目的是保留三种类别的覆盖；这是设计过的子集，不能外推北京市总体景点分布。

逐行证据：[source_profile.csv](../results/data_eda/eda-001/source_profile.csv)、[cleaning_decisions.csv](../results/data_eda/eda-001/cleaning_decisions.csv)。后者四种互斥状态为范围外88、类别外65、合格未选82、选中100，合计335。

## 3. 原始一行怎样变成可计算的数据

真实例子：**颐和园，源CSV第6行**。这与后文“北京梨园剧场”训练样本是两个独立例子。

| 原始字段/值 | 处理后 | 为什么 |
|---|---|---|
| `id="4"` | `id="BJ0004", source_id=4` | 稳定ID连接工具、数据库和行程；不是新编号覆盖来源 |
| `type="文化旅游区"` | `category="culture"` | 固定映射；保留 `source_type` |
| `price="30.0"`（元） | `price_cents=3000` | Decimal精确转整数分，避免浮点金额误差；缺失不能补0 |
| `opentime="06:00", endtime="20:00"` | `open_minute=360, close_minute=1200` | 午夜起的分钟，便于时间约束计算；只处理同日区间 |
| `recommendmintime="0.5"`（小时） | `stay_minutes=30` | 最短建议小时×60向上取整；没有把0.5误当分钟 |
| `recommendmaxtime="1.0"` | 保存在原始记录，调度采用最短建议值 | 没有同时把最大建议当作另一条观察 |
| `lat="40.008817", lon="116.280234"` | 原值转数值，坐标系标记未指定 | 没有进行无依据的坐标系转换 |
| 没有逐景点更新时间 | `source_updated_at=null` | 保留未知，不能用下载时间冒充数据更新时间 |

SQLite 含 `cities / attractions / travel_times / metadata`。每个景点保留 `source_revision / source_release / source_member / source_row / source_record / source_url`；金额为整数分、时长为分钟、坐标为数值、缺失元数据为null。数据库文件SHA256为 `cec298cfb4112e68ab066e54ba2b269371e99d9d25f0ca3858c5f1520a95f06a`，逻辑内容SHA256为 `41ac71ff377f8d94ad5dfe286ece09ea555992f0c113e6728c1d705f0712387c`。应用只读该快照。

交通边用球面距离向上取整为米；时长=`ceil(距离/500)+5`分钟，费用=`1200+ceil(距离米×200/1000)`分。100×99=9,900，不含自身边。它们全部有 `is_estimated=1` 与固定 `taxi_estimate_v1`。估算时长中位23、最大81分钟，费用中位29.71、最大87.99元；这些是构造环境的数值描述，不能称为真实出行统计。只计景点间移动，不含首末段、酒店、餐饮。

## 4. POI EDA：观察、含义和局限

![类别、正价票价、停留和坐标分布](../results/data_eda/eda-001/figures/03_poi_profile.png)

| 检查 | 结果 | 解释 |
|---|---:|---|
| 原始10字段空白数 | 0 / 335行 | 格式完整，不证明现实信息正确 |
| 原始重复源ID / 重复名称 | 0 / 0 | 本版本无需去重；不能虚构去重工作量 |
| 最终文化/自然/艺术 | 55 / 32 / 13 | 配额选择结果，有选择偏差 |
| 票价0 / 正价 / 缺失 | 68 / 32 / 0 | 0是源观察值，不能解释为当前免费 |
| 正价票价中位 / 最大 | 32 / 698元 | 有长尾；未核实前不随意删除698元记录 |
| 建议停留最小 / 中位 / 最大 | 30 / 90 / 180分钟 | 采用源最短建议，不能代表真实游玩时长 |
| 未知更新时间 / 未核实CRS | 100 / 100 | 完整性与现实有效性需要分别报告 |

图中的经纬度散点仅呈现源坐标和筛选范围，没有在线底图、道路或导航含义。机器可读数据在 [poi_profile.csv](../results/data_eda/eda-001/poi_profile.csv)。

## 5. 需求与专家轨迹是怎样生成的

生成器：[generate_formal.py](../source_code/data_pipeline/generate_formal.py)。固定seed42，先生成不同有效约束、做可行性检查和组归属保护，再生成语言与修复轨迹，没有用同一任务改写凑足2,000条，也没有调用外部LLM。

1. 从同一100-POI环境采样2–4景点、文化/自然/艺术偏好组合、必访/排除、预算和可用时段。普通预算候选为50–700元（整数元步长），时间与类别选择遵循代码固定规则。
2. 可行任务需要离线候选池内确有合法路线。有限候选无解仅作为拒收原因，**不**自动标全局无解。无解任务通过零预算或1分钟时窗构造，并要求独立validator给出全局必要下界证明。
3. 规范请求键、同必访锚点族、相同无序专家目标集合构成连通组；归属在语言/修复生成前固定，并保护初始smoke的heldout。split还使用独立表达模板。
4. 必访名称先经真实search发现ID；再检索候选、get详情、create验证和final。无必访通常3调用，带必访通常4调用；修复样例在正确create之前故意尝试一次预算不匹配或未知ID，共5调用。
5. 专家与模型使用同一工具和validator；离线solver仅提供训练标签。运行时工具不会替模型求解、替换景点或放宽原预算/截止时间。

| split | 任务 | 连通组 | regular | repair | infeasible | 无必访 | 含排除 | Native SFT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 2,000 | 86 | 1,400 | 300 | 300 | 400 | 679 | 2,000 |
| val | 200 | 29 | 140 | 30 | 30 | 40 | 80 | 200 |
| test | 200 | 18 | 140 | 30 | 30 | 40 | 72 | **0** |

“含必访/含排除”是可重叠标记，不能相加当总人数。test的repair是请求类型标记，模型没有收到专家修复过程或参考路线；170条可行任务由140常规+30修复类型构成，另外30条无解。SFT仅加载train，val用于验证/选模，test用于独立最终评测。

![合成请求类型、预算、景点数量和约束标记](../results/data_eda/eda-001/figures/04_task_distributions.png)

预算中位数为train354.50、val378.50、test377.50元；零预算分别147/16/17条，是无解教学设计。可用时窗中位数为570/570/585分钟，最小1分钟；不能把这些极短时窗当异常数据直接删掉。景点数量train为730/687/583，val83/63/54，test78/68/54（分别2/3/4点）。

偏好是多标签：culture/nature/art在train分别出现1004/895/728次，val94/78/84次，test138/76/55次；同一请求可偏好多类，总数可能超过任务数。例如文化偏好train50.2%、test69.0%，说明保护锚点与筛选后各split分布并非完全相同。这里只做事后描述，未据此调整训练或归因模型性能。

所有规定的跨split group/task/request/utterance/anchor/template/target_set交集为0，原始检查见 [data_verification.json](../results/p3_formal/data_verification.json)。共享100 POI不是共享同一任务答案，但也不是未见城市测试。2,000任务仅86个组，不能当成2,000个相互独立的需求族；还没有真实用户测试。逐任务公开特征见 [task_profile.csv](../results/data_eda/eda-001/task_profile.csv)，没有导出test oracle答案。

![实际保存的专家工具交换](../results/data_eda/eda-001/figures/06_tool_trajectories.png)

2,200条train/val轨迹包含search 3,960、get 2,200、create 2,530，共8,690次工具交换。8,030次OK、660次负响应，其中UNKNOWN_ID170、CONSTRAINT_MISMATCH160、CONSTRAINT_VIOLATION329、TIME_EXCEEDED1。这些负响应来自330条修复和330条无解样例，用来学习纠错或带范围的拒绝；不是脏样本、模型准确率或模型失败统计。P3已逐项重放全部事件，本次从保存的调用/响应配对重新计数，并与元数据一致；未重跑训练。细表：[tool_events.csv](../results/data_eda/eda-001/tool_events.csv)。

## 6. LLM项目的数据表示重点

本项目没有另造传统分类特征或拟合新的词表。表示链为：**源CSV字符串 → 有单位和来源的SQLite → Pydantic TaskSpec/工具参数 → 原生对话JSONL → 官方token IDs与loss labels**。

- `TaskSpec`保存city、整数预算、起止时间、景点数量、偏好、必访/排除ID；共享校验器验证硬约束。
- `native_sft/*.jsonl`每行只有`conversations`，每条message使用原生role/content；system中的`tools`、assistant中的`tool_calls`必须是**JSON字符串**，不是随意拼进content的第二份标签。task_id/split/seed等在独立metadata文件中，不作为训练提示。
- 原始tokenizer、模板、架构不改；固定保留模板空think，不要求长CoT。工具响应经官方模板包在user消息中，语义角色仍是tool，不能因此误监督它。
- `input_ids`为3072个整数；`labels`同长度。system/user/tool、assistant头部和padding为−100；assistant调用/终答正文与EOS为目标token ID。因果loss用`logits[:, :-1]`预测`labels[:, 1:]`。
- 先减少重复schema/响应字段与返回条数，再选择3072；加载器对超长直接报错，禁止截断掉最后调用/终答。

![文本长度及平均监督/上下文/填充分解](../results/data_eda/eda-001/figures/05_token_supervision.png)

| split | 文本P50 | P95 | P99 | 最大 | 文本tokens | 监督tokens | 固定计算tokens/epoch |
|---|---:|---:|---:|---:|---:|---:|---:|
| train | 2410 | 2668.1 | 2747 | 2781 | 4,859,584 | 709,845 | 6,144,000 |
| val | 2414 | 2706.1 | 2750.05 | 2781 | 487,574 | 71,038 | 614,400 |

全部2,200条文本均超过2048，3072下截断为0。train平均每条约355监督token、2075忽略文本token和642 padding，文本利用率79.09%；不能把每条3072个位置全部称为监督token，也不能用较短文本长度替代实际固定长度计算成本。test没有对应专家SFT token分布。

### 一条实际样本的监督位置

取train的 `task-00150989479bc82d`：北京09:00–20:00、499元、文化偏好、必须包含北京梨园剧场、2景点。第一工具调用实际为 `search_attractions(city="北京", query="北京梨园剧场", limit=1)`；保存的响应包含 `BJ0163`、票价8800分，ID来自检索结果。

![单条真实训练样本逐token角色与loss掩码](../results/data_eda/eda-001/figures/07_native_representation.png)

该样本2394文本token+678 padding=3072，346个监督目标。assistant消息含371个位置，其中25个头部位置忽略；不能按“整个assistant角色都参与loss”粗略统计。此次只重新加载tokenizer，调用原loader及独立offset参考核对这一样本，没有加载模型权重或做forward/backward。

可检查 [loader规范化后的JSON样本](../results/data_eda/eda-001/native_sft_example.json)（可选字段显示null）、[实际模板文本](../results/data_eda/eda-001/native_rendered_example.txt)、[3072行token_id/label/role逐位置表](../results/data_eda/eda-001/sample_token_mask.csv) 和 [2200行token统计](../results/data_eda/eda-001/token_profile.csv)。图中展示的是专家训练数据，模型效果请另见 [EVALUATION.md](EVALUATION.md)。

## 7. 图表、代码与复现

本地应用 **Data & Experiments** 中新增三个数据视图：Source & processing / Requests & tools / Training representation。每张图提供SVG下载。7组图各保存PNG（报告插图）与SVG（矢量），英文图内标签配合本文中文解释，不依赖外部地图、字体下载或在线图表服务。

```bash
# 首次生成；输出目录必须不存在，避免覆盖历史分析。
make data-eda EDA_RUN=results/data_eda/eda-002
make data-eda-plots EDA_RUN=results/data_eda/eda-002
make data-eda-verify EDA_RUN=results/data_eda/eda-002

# 只核验本次已有结果，不重算或改写它。
make data-eda-verify
make app-build
make app
```

采集用原47包Mac环境；绘图用11包`requirements-analysis.lock`环境，无新依赖。入口为 [audit_data.py](../source_code/data_pipeline/audit_data.py)、[plot_data_eda.py](../source_code/visualization/plot_data_eda.py)、[verify_eda.py](../source_code/data_pipeline/verify_eda.py)。`manifest.json`保存原始输入、tokenizer和生产代码SHA；`figure_manifest.json`保存绘图表格、renderer和14个图文件SHA。`historical_integrity.json`检查原冻结75文件及独立test身份均保留。

**版本边界**：这些新增EDA模块是P4完成后的说明代码。旧评测runner严格比较当时完整源码集合，新增模块后直接在HEAD运行旧冻结评测会拒绝；这是预期的版本保护。历史评测应使用固定commit `a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c` 或保存的精确源码副本。没有修改frozen.json、放宽检查或重算旧test来让新源码冒充旧源码。

本次仅补数据证据和表达，仍需将这些观察整合进最终报告、与真实独立test失败分析联系，并完成既有课程交付清单。数据快照有效性、合成覆盖偏差、组相关性与跨城市泛化局限都应随结果一同报告。
