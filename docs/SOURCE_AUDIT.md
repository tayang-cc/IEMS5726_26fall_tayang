# P0 来源与兼容性审计

核验日期：2026-12-04（Asia/Shanghai）。P0、P1均已通过；固定来源与上游模型不变。本文不包含领域训练或独立模型任务评估结果。

## 1. 方法与证据

完整阅读 PROJECT_SPEC.md（277行）及课程 PDF（13页，全文提取并逐页渲染检查）。原文件未修改，SHA256见 `results/p0/acceptance.json`。

源码按 commit、模型/数据按 HF revision 固定。全部 HF 文件清单、大小、LFS SHA256、访问时间：`results/p0/hf_metadata/`；GitHub 完整文件树：`results/p0/github_metadata/`；实际下载记录：`results/p0/download_manifest.json`；字段/行数：`results/p0/data_profile.json`。

本机 GitHub 无认证 API 返回403 rate limit，MiniMind/Agent-STAR完整和稀疏克隆下载不稳定。已停止本次慢速完整克隆，改用 GitHub 连接器获取固定 commit 的核心文件，验证 Git blob SHA1并保存SHA256。MiniMind必要代码随项目vendor，保留原始许可证和归属，上游文件未修改。ChinaTravel浅克隆成功。没有依赖来源不明的镜像或他人的本地模型。

## 2. 来源、版本与许可证

### 2.1 源码

| 官方来源 | 固定 commit | 实际检查 | 许可与用途 |
|---|---|---|---|
| [MiniMind](https://github.com/jingyaogong/minimind/tree/96de8920ad12d888fb5c1c8ab4a42065f4c2ed98) | `96de8920ad12d888fb5c1c8ab4a42065f4c2ed98` | 文件树54项；model、tokenizer、dataset、SFT trainer、utils、推理/转换脚本 | 根LICENSE为Apache-2.0；vendor原文，不修改架构/词表/模板 |
| [ChinaTravel](https://github.com/LAMDA-NeSy/ChinaTravel/tree/f445e0011f42594fcc29b8c752ece06ded9a8218) | `f445e0011f42594fcc29b8c752ece06ded9a8218` | 源码仓库164个文件；工具、单位换算、约束检查、文档 | 代码/文档MIT；数据另有CC BY 4.0，不能混淆 |
| [Agent-STAR](https://github.com/WxxShirley/Agent-STAR/tree/14aa665d5d0c7256e8de4168c8ab3889d2e6658e) | `14aa665d5d0c7256e8de4168c8ab3889d2e6658e` | 文件树1306项；三步合成、SFT YAML、约束检查 | **根目录/DataSynthesis未发现适用LICENSE**；RL/LICENSE与RL/verl/LICENSE不能外推覆盖其他目录。只参考思路，不复制该部分代码进交付包 |

MiniMind选中文件原始哈希见 `minimind_selected_files.json`。上游含其他训练方法不表示本项目执行它们；这里只使用官方Dense SFT起点及full SFT路径。

### 2.2 模型和数据

下列仓库API均实测可访问，private=false、gated=false，无需账户token。

| 官方仓库 | 固定 revision | 实际核验与许可 |
|---|---|---|
| [minimind-3-pytorch](https://huggingface.co/jingyaogong/minimind-3-pytorch/tree/edba70ec15e06bc4280fbb96ac3383d73a7eab91) | `edba70ec15e06bc4280fbb96ac3383d73a7eab91` | Apache-2.0；下载并strict-load full_sft_768.pth；其余权重仅核验元信息 |
| [minimind-3](https://huggingface.co/jingyaogong/minimind-3/tree/f92512d4cd6142fa9acc0d6022375049a8974bf6) | `f92512d4cd6142fa9acc0d6022375049a8974bf6` | Apache-2.0；下载config/tokenizer/template，未下载model.safetensors |
| [minimind_dataset](https://huggingface.co/datasets/jingyaogong/minimind_dataset/tree/312afb4f76391145c6902f765bb51691c09a12f5) | `312afb4f76391145c6902f765bb51691c09a12f5` | card同时标Apache-2.0与CC-BY-NC-2.0；只读card/文件清单，未下载大训练集、未统计行数；默认不引入replay |
| [ChinaTravel query](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel/tree/a7d893afb628af6ca181625b6c7cca2d60a6bccb) | `a7d893afb628af6ca181625b6c7cca2d60a6bccb` | CC BY 4.0；14个CSV已下载并计数/检查schema |
| [ChinaTravel-Sandbox](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox/tree/885c7dad143bf040238ddca263f4788d582ee0f4) | `885c7dad143bf040238ddca263f4788d582ee0f4` | CC BY 4.0；下载中文raw ZIP、manifest、官方SHA256SUMS；主POI来源 |
| [Agent-STAR-TravelDataset](https://huggingface.co/datasets/xxwu/Agent-STAR-TravelDataset/tree/d644daaffe2c6a1ec63d86c70fe4c639215f28ee) | `d644daaffe2c6a1ec63d86c70fe4c639215f28ee` | card标MIT；六个JSONL均审计；是需求/约束，非SFT轨迹 |
| [Agent-STAR-TravelDatabase](https://huggingface.co/datasets/xxwu/Agent-STAR-TravelDatabase/tree/985c8c7ba3e6beb986b3b0a55a2b064d18f2e68e) | `985c8c7ba3e6beb986b3b0a55a2b064d18f2e68e` | card仅有license:mit，缺详细溯源细则；检查四个小CSV，305MB flight表只查元信息；不用于本项目数据库 |

依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，可制作/分享署名衍生数据，需保留归属、链接许可、说明修改。P1对抽样、字段转换、类别映射、估算字段写变更清单。不得把Agent-STAR card的MIT标注外推为全部第三方原始数据的授权，或把MiniMind通用数据一概视作Apache。任何模型/数据发布仍须用户授权。

### 2.3 Agent-STAR模型仅核验元信息

| 官方SFT模型 | revision | safetensors合计字节数 | card许可 |
|---|---|---:|---|
| [1.5B](https://huggingface.co/xxwu/Agent-STAR-SFT-1.5B) | `b3d55c10e763231d13f591bfa2ad2cb99d19b981` | 3,087,467,144 | other |
| [3B](https://huggingface.co/xxwu/Agent-STAR-SFT-3B) | `dfb0d943ad8c7a1d6a5e38064a75a6f4e8b4e503` | 6,171,927,000 | other |
| [7B](https://huggingface.co/xxwu/Agent-STAR-SFT-7B) | `945532c2ca454caaf1f62d1c42916cbec0a2973a` | 15,231,271,864 | other |

三者backbone为Qwen2.5-Instruct，均未下载/运行，不能替代约64M MiniMind。other没有给出充分明确的再分发细则，不能宣称其模型MIT。README列出的RL权重不使用。

## 3. MiniMind实际接口与Mac推理

### 3.1 官方权重、配置与环境

- 文件：`models/official/minimind3/full_sft_768.pth`，137,683,346 bytes。
- SHA256：`5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0`，与官方LFS一致。
- 91个FP16 state-dict tensor；CPU FP32 strict=True加载，missing/unexpected keys均为空。
- 实测唯一参数 **63,912,192**；Dense、hidden768、8 layers、vocab6400、8 query heads/4 KV heads、head_dim96、intermediate2432、tied embedding、RoPE theta1e6。固定配置见 `source_code/configs/minimind3.json`。
- tokenizer.json与Git blob `e6ca86c9335a4bbbc1ffda03f479c076d4cdf4ba`完全一致。使用**固定Git commit内的tokenizer_config.json**；HF配套config/template字节有差异，不混用。
- HF config声明Qwen3ForCausalLM，原生pth用MiniMindForCausalLM。上游转换脚本存在且默认转换full_sft；本阶段未转换模型，也未证明HF safetensors与pth逐tensor等价。

实测机器：M1 Pro、10核、32GiB、macOS27.2.1 arm64。原目录继承Downloads无关Git仓库；已建立项目独立Git，分支codex/p0-source-audit，未修改父仓库。

系统python3为3.9.6、conda Python为3.14.7，均未改动。项目.venv为Python3.12.16；torch2.6.0、transformers4.57.6、datasets3.6.0、numpy1.26.4、pandas2.2.3、pyarrow19.0.1、jinja2 3.1.2。完整依赖：`requirements-mac.lock`；环境：`results/p0/environment.json`。MPS built/available为true，CUDA false。

首次解析误选Arrow26，实际导入报requires NumPy2.0，已按上游Arrow<26约束固定19.0.1并重测通过。未安装CUDA、Slime、Megatron、vLLM或RL设施。

### 3.2 真实短推理

相同权重/输入（25和261 prompt tokens）、greedy、seed42、KV cache、4 CPU threads、8-token warmup、max_new_tokens96、open_thinking=false。每配置独立进程依次执行，计时含该次prefill+decode，不含导入/加载/预热；MPS前后synchronize。**仅两个兼容性探针，非均值/P95或旅行评估。**

| 配置 | 短中文15 tokens | 工具输出33 tokens | 进程峰值RSS | MPS tensor/driver采样峰值 |
|---|---:|---:|---:|---:|
| CPU FP32 | 0.1694s / 88.55 tok/s | 0.4026s / 81.97 tok/s | 746.83MiB | 不适用 |
| MPS FP32 | 0.9116s / 16.46 tok/s | 2.4466s / 13.49 tok/s | 992.81MiB | 292.05 / 1,139.00MiB |
| MPS FP16 | 0.9464s / 15.85 tok/s | 2.6257s / 12.57 tok/s | 1,014.25MiB | 146.22 / 212.89MiB |

RSS含导入/加载/预热；MPS每50ms采样，非严格硬件高水位。统一内存值不能相加。原始输出、token IDs、完整prompt/配置见 `results/p0/inference_*.json`。先默认**CPU FP32**，完整多轮任务在P4再测。

三个配置均实际生成可解析请求：`{"name":"search_attractions","arguments":{"city":"北京"}}`。P0只解析，未把请求当成已执行工具或旅行成功。

### 3.3 原生格式、模板与监督

实测SFTDataset读取JSONL顶层conversations。message有role/content/reasoning_content/tools/tool_calls；附加字段按Features为string，tools/tool_calls需存JSON字符串、由loader解码。不要直接传嵌套对象给Arrow schema，也不要在content重复拼接同一调用。

system.tools进入模板；assistant.tool_calls转为tool_call标签；tool消息变成**user role中的tool_response**。generation prompt用open_thinking=False预填空思考标签。

探针：`native_tool_fixture.jsonl`、`native_tool_render_with_think.txt`、`native_tool_render.txt`、`native_protocol_check.json`。仅1条真实POI字段的序列化样本，不是专家数据或train/val/test。

- 保留空标签402 tokens；本次seed42原生后处理移除后390；max_length768，无截断，padding378。
- 移除后监督53 tokens，覆盖assistant工具调用/最终回答；system/user/tool/padding均为-100，assistant header不监督，终止标记监督。
- labels[j]=input_ids[j]；模型内部logits[:-1]对labels[1:]。实际无梯度forward与独立CE一致（1.32758975），只是兼容性检查，非val loss/效果指标。
- 畸形标签、未知工具、arguments类型错误、重复JSON key、NaN等6个负例均拒绝；解析器不执行工具。

**P1处理事项**：原生post_processing_chat以80%概率移除空思考标签；无tools样本还可能随机补system。薄包装将固定为**保留空标签**、统一system消息，保持官方模板/tokenizer/架构。原生labels通过标记扫描，需拒绝原始内容内控制标签，并对完整多轮样本再次做mask/截断检查。

### 3.4 训练脚本

已实际执行train_full_sft.py --help，输出 `results/p0/train_full_sft_help.txt`，没有训练。

- from_weight默认**pretrain**；必须显式full_sft，禁止none/随机初始化。
- init_model输入默认`../out/full_sft_768.pth`，相对trainer目录；**--save_dir只改变输出，不自动改变初始化输入目录**。P2增加显式路径和strict=True预检；原生init_model是strict=False。
- save_interval/epoch末覆盖同名FP16推理文件；另有`../checkpoints/*_resume.pth`，不足以保存所有关键epoch。P2增加不可覆盖的step/epoch版本及配置/tokenizer/log备份。
- 恢复状态有model/optimizer/epoch/step/world_size/scaler等，但不完整保存所有RNG；P2补齐RNG、配置和代码版本，实际验证恢复。
- CUDA设备不原生支持BF16时resolve_dtype会退回FP16。AutoDL实际设备/吞吐/费用尚未验证。

## 4. ChinaTravel数据实查

### 4.1 结构与行数

query仓库不含POI数据库，补充官方Sandbox属于补齐来源。release为2026.08.2，下载日不是逐POI采集日期。中文raw ZIP为1,027,737 bytes，SHA256 `42d95ff7b8f96574d0ee972ca77599258e4854a219617868caeb462b79c715bd`；132个成员逐一通过官方SHA256SUMS.zh。raw ZIP保持原样；Parquet仅是方便查看的规范化表。

| 城市 | 景点数 | 关键字段缺失/无效坐标/无效票价 | 票价0 | 跨夜或起止相等时段 |
|---|---:|---|---:|---:|
| 北京 | 335 | 均0 | 224 | 0 |
| 成都 | 333 | 均0 | 238 | 2 |
| 重庆 | 347 | 均0 | 238 | 0 |
| 广州 | 339 | 均0 | 267 | 1 |
| 杭州 | 377 | 均0 | 241 | 0 |
| 南京 | 323 | 均0 | 233 | 2 |
| 上海 | 360 | 均0 | 246 | 0 |
| 深圳 | 306 | 均0 | 264 | 2 |
| 苏州 | 359 | 均0 | 250 | 1 |
| 武汉 | 334 | 均0 | 264 | 1 |
| 合计 | 3413 | 格式合法不代表现实准确 | 2465 | 9 |

各城ID/name无重复、坐标非零、建议停留范围合法；详细类别/132文件列表见data_profile.json。

query实测：easy300、medium150、human154；preference_base50与preference0–5各50；human1000为1000（只有uid/nature_language）；phase2两个part各1000，competition_test100。存在子集/改写关系，不能加总为独立样本或直接当互斥split。

常见字段：uid/tag/start_city/target_city/days/people_number/limit_rooms/limits_room_type/hard_logic_py/nature_language/nature_language_en；preference和phase2各有额外字段，逐文件schema见data_profile.json。hard_logic_py存在Python literal list和JSON list差异，只安全解析审计，**不eval数据代码**。本项目重新构造范围内typed任务/专家轨迹/独立split。

### 4.2 POI字段、单位、局限

| 原字段 | 核验与后续处理 |
|---|---|
| id | 城市内整数，跨城不唯一；派生稳定城市前缀并保存source_id |
| name/type | 中文名称与类别；偏好映射保留原类别和版本 |
| lat/lon | 十进制度数，全局范围合法；**逐条坐标CRS未得到证明**，地图只作示意 |
| price | 人民币元的小数字符串；Decimal转分币整数；0是快照值，不能宣称当前免费或把缺失补零 |
| opentime/endtime | HH:MM；其他城有跨夜；北京首版不推断周闭馆、预约、节假日 |
| recommendmintime/recommendmaxtime | **小时**，上游concept_func.py明确乘60；必须转分钟 |

无需先补造坐标/票价/营业时间；仍缺逐条采集日期、来源URL、CRS、预约/票种细则。用release/revision标识静态快照，不伪造更新时间。

### 4.3 交通与首城决定

raw有subway JSON、POI和城际train/airplane文件。现有Transportation.goto不是实测全景点时间矩阵：walk按直线距离/5km/h；taxi按直线距离/40km/h与统一费用阶梯；metro有图搜索，但时间仍用距离/假定速度。不能把源码工具当真实导航数据。

选**北京**：335条字段完整、12类，无跨夜记录，历史/博物馆丰富。中央矩形lat39.75..40.10、lon116.10..116.65有247条候选；P1按固定类别配额/排序取100条，兼顾文化/自然/艺术与源零价/收费，排除远郊长途。P0时尚未生成最终子集，P1已完成（见第7节）。首版用有明确参数与估算标识的离线距离交通、示意连线，不复制完整交通环境。

## 5. Agent-STAR实际适用性

三步源码是采样结构化约束、启发式可行性检查、LLM回译英文query。step2使用均价/乘数及约0.7预算阈值，不是精确求解证明；step3依赖DeepSeek或gpt-oss endpoint。本项目只参考顺序，采用自己的确定性solver与独立validator、规则语言模板，不调用这些API。

实测TravelTotal_17K有**17,594条**；Easy/Medium/Hard/Mixed各1000；Val180为180。字段org/dest/days/date/visiting_city_number/people_number/local_constraint/budget/query/level，部分有id/data_source；全部没有conversations。它们不是README所述1K successful SFT trajectories。SFT YAML的dataset名也不能视为已公开轨迹文件；cutoff_len20480、Qwen2.5、LLaMAFactory不迁入64M方案。

任务涉及美国城市、2022日期、3/5/7天、酒店餐饮航班，超出MVP。小表实测attractions5302（Name/Latitude/Longitude/Address/Phone/Website/City，**无票价/营业时间**）、accommodations5047、restaurants9551、distance17602（cost有缺失）。305MB flights未下载，不报告其行数。不将此库用于中国一日游，不复制完整环境或运行RL。

## 6. 技术假设调整记录

| 原假设/风险 | 实际证据与决定 |
|---|---|
| query链接足以获得数据库 | 增加固定官方Sandbox来源 |
| MPS一定更快 | 当前短探针CPU更快；默认CPU FP32，完整任务后续再测 |
| 原数值直接可用 | 价格元转分币，建议停留小时转分钟 |
| loader处理确定且训练推理一致 | P1固定空标签/system，不改原模板 |
| --save_dir改变权重输入位置 | 实际只控制输出；P2显式输入路径/strict预检 |
| 原生保存足以保留关键权重 | 实际同名覆盖；P2版本化epoch/step备份并补RNG |
| Agent-STAR公开JSONL可直接SFT | 实际是长程query；只参考方法，自建专家轨迹 |
| Agent-STAR整个项目MIT | 根代码无明确适用许可，模型other；不复制/使用其代码与权重 |
| 字段齐全等于实时准确 | 0票价多、缺CRS/日期；静态快照与估算标签贯穿Demo |

以上均为实现调整，**没有改变官方约64M基座、仅SFT、单城市一日、本地Demo的核心目标**。P0时尚无完整轨迹长度，P1结果见第7节；AutoDL报价/吞吐、训练成本/SFT提升仍未验证。下一阶段门槛见IMPLEMENTATION_PLAN.md，实际状态见PROGRESS.md。

## 7. P1后续核验与调整（2026-12-04）

- 在同一raw ZIP/revision上选出100个北京POI，类别55/32/13，所有335行的决定与原始字段保留；68个源零价继续标未核实。无需另加POI来源或伪造缺失字段，CC BY归属/变更说明见DATA_CARD.md。
- 新增9900条情境交通估算，不声称复用真实道路时间；固定参数独立于模型/答案。运行时不调用专家solver。
- search_attractions增加可选字面名称query，完全匹配优先以解决子串歧义，仍为三工具。需求只提供名称，训练轨迹先真实检索ID；预算可查超标POI用于解释，但create始终强制原预算/时段。
- 固定官方模板/词表，使用外部FixedSFTDataset包装处理随机空标签/system问题，拒绝控制注入和静默截断；vendor哈希不变。
- 100训练+20验证完整轨迹的实测长度2165–2761（val最小2304），压缩schema/响应后选择3072，原768/1024假设不适用。所有120条mask/shift检查通过，最长样本实际无梯度前向通过；CUDA显存/费用与学习效果未验证。
- 增加Pydantic2.11.5做同源工具schema/参数校验；Mac依赖总47包，P0原43包锁文件保留。项目已有单元/集成39测试和可重建/重放证据，见results/p1/acceptance.json。
- 原P0关于“尚无完整轨迹统计”的历史状态已由本节更新；正式数据规模、SFT权重、模型成功率/成本仍没有结果。

## 8. P2训练入口与平台核对（2026-12-04，本地准备）

- 针对原训练入口默认pretrain、strict=False、同名覆盖与缺少完整RNG恢复，新增项目自己的受限smoke入口`source_code/training/train_sft.py`，继续复用原始模型/模板/label算法，不修改vendor。默认只预检；执行只接受官方full_sft哈希、100/20冻结数据、3072完整长度、Linux单卡CUDA和明确费用参数。
- 根据[PyTorch官方2.6安装表](https://pytorch.org/get-started/previous-versions/)，选择CUDA12.4构建；在Mac只跨平台解析Linux CPython3.12依赖并生成带SHA256的独立锁文件，没有把CUDA包装到Mac虚拟环境。安装和GPU兼容性仍需真实AutoDL验证。
- AMP实现参照[官方2.6文档](https://docs.pytorch.org/docs/2.6/amp.html)：FP32模型/optimizer，原生BF16优先，FP16使用GradScaler；token加权验证与梯度累积使用真正的shift后监督token数。固定确定性和CUBLAS环境参照[官方可复现说明](https://docs.pytorch.org/docs/2.6/notes/randomness.html)，不承诺跨设备/版本逐位相同。
- checkpoint采用独立group/epoch目录、推理与恢复权重、哈希/原子发布、最新与最佳已更新权重指针；保存全部配置、tokenizer、项目Git来源、上游revision、精确源码/依赖副本。另有第二份完整备份、Mac逐checkpoint strict-load和val首调用探针入口。合成状态序列化测试不能代替真实CUDA断点恢复与训练验收。
- [AutoDL标准环境目录](https://api.autodl.com/docs/env/)与[Pro实例数据说明](https://www.autodl.com/docs/instance_pro_data/)的磁盘规则不同，不能硬编码所有实例具有同样持久性。操作文档要求确认挂载/空间，下载全部关键权重并在Mac校验后才释放实例；[官方下载说明](https://www.autodl.com/docs/down/)支持使用SSH/SCP等方式传回本地。
- 当前不包含真实GPU报价、实例可用性、吞吐/显存、训练loss或效果结论。CPU预检、合成状态测试和上传包解包证据统一记录到`results/p2_preparation/`；完整执行步骤见`AUTODL_SMOKE.md`。P2必须在真实训练、备份回传和Mac val均完成后才能标通过。

## 9. 用户指定直接正式训练的调整（2026-12-04）

- 用户已经开机、报告单价1.88元/小时，随后明确取消预算上限并跳过独立smoke。本轮按最新用户指示检查后直接进行2000条正式SFT，不将未执行的smoke标为通过；解释和固定参数见DIRECT_FORMAL_SFT.md。
- 实机GPU报告RTX4090、24564MiB，driver595.91.07、BF16可用；Python3.12.3，镜像实际torch2.5.1+cu124，与先前截图不同。因此建立独立venv安装锁定2.6.0/CUDA12.4，不能假定截图等于运行环境。挂载数据盘50G，独立文件存储200G。
- formal-v1在同一许可快照上生成2000/200/200，加入普通与排除需求，并保护初始smoke heldout。8690工具事件/2200 mask与实际无梯度shift检查、逐字节重建均通过，详见DATA_CARD及results/p3_formal；尚无模型训练效果结论。
- 原有CostGuard保留，新增显式--no-cost-cap以记录用户豁免，cap=null。真实开机时间未知，仅从首次成功连接2026-12-04T14:41:01Z记录部分费用估算，不伪造预算或完整账单。原P0/P1/P2准备证据作为历史保留。

## 10. 正式SFT后的实机复核（2026-12-05）

- 上述各节“待验证”是各阶段当时状态。本轮已完成同一官方权重、架构、tokenizer和原许可证下的全参数SFT；不是Pretrain或RL。MiniMind vendor仍逐文件保持原样，训练包commit为`25e08bcaf224fa7f012de6e10e15c2034e1e0850`，运行精确代码/依赖副本归档；官方base SHA256未变。
- 独立Linux环境按原哈希锁完成61包核验，torch2.6.0+cu124、CUDA12.4、Python3.12.3。网络超时、pip check只检查已装包和并发下载临时文件冲突均有真实诊断及修复记录。用户要求停用Mac离线包方案后，余包全部在服务器下载；同版本CUDA分发包先核RECORD再复用，不换依赖版本。[AutoDL网络加速文档](https://www.autodl.com/docs/network_turbo/)用于GitHub/HF，未视为PyPI源；当时代理失败不隐藏。
- formal-v1仍来自相同ChinaTravel北京100 POI，CC BY归属和静态/估算局限不变；2000/200/200、分组隔离、2200 mask、8690事件重放与再生成证据保存。Agent-STAR仍只参考方法，无其代码/权重/长程数据进入训练。
- RTX4090原生BF16、batch4×3072正式前向/反向共1000有效更新，CUDA分配峰值7,044,913,664 bytes、进程219.4805秒；未发生NaN/OOM/overflow。200条GPU val token NLL从0.694742至0.019217；这些是teacher-forced损失，不是完整规划准确率。
- 4个推理/恢复版本均已返回Mac；80源文件SHA256、4个推理及4个FP32恢复strict-load、全部90参数optimizer状态通过，89个推理tensor键数值改变。相同200条val在Mac CPU FP32实测NLL=0.0191881893，3首调用可解析。CUDA连续/断点更新等价未实测，test完整任务评估未执行，模型/数据未发布。
- 用户已报告关闭实例；完整权重在`models/travel/formal-001/`，不需要开云卡完成下一阶段本地评估。技术验收PASS与费用估算见`results/p3_formal/acceptance.json`、`training_metrics.json`；完整账单未知，不能以训练进程时段约0.1146元作为总费用。

## 11. 本地完整评测与应用后续核验（2026-12-05）

- 第10节的“test尚未执行”是P3完成时的历史状态。现已在固定Mac CPU/FP32方案上
  完成200任务×4模式，保留800输出，2780工具事件重放一致；实际SQLite SHA256仍
  `cec298cfb4112e68ab066e54ba2b269371e99d9d25f0ca3858c5f1520a95f06a`，源权重不变。
  SFT可行49/170、拒绝23/30；系统整理只提高拒绝至26/30，未改变模型或训练路线。
- FastAPI0.165.1/Starlette1.10.0/Uvicorn0.55.0独立55包，完整原47包版本相同；
  Vue3.5.47、Vite8.4.1、TypeScript5.9.3与vue-tsc3.3.14实际构建通过，版本来源为
  npm元数据和真实安装锁。源码API实查发现原生telemetry logger签名不兼容；关闭
  本项目不使用的原生telemetry后真实health/模型流程通过，不改项目业务指标。
- Vite实际处理静态绝对API图表src为import，改动态绑定后通过。独立11包Matplotlib
  环境输出真实PNG/SVG/PDF；应用使用原生离线SVG地图和实际结果图，代替计划中的
  Leaflet瓦片/ECharts依赖，降低离线部署复杂度。数据/任务/精度声明未扩大。
- 实际HTTP/现场模型及桌面/手机检查通过；控制Python外部连接被拒情况下仍能运行，
  页面请求仅localhost/内联资源。连接器超时后使用本机隔离Chrome158，不触碰个人
  浏览器会话。第三方版本/许可证与前端runtime版权副本已保存；模型/数据未发布。
- 以实际数据为准：现场三点成功例是故宫博物院、国博、**颐和园**，不是先前沟通中
  误写的天坛。所有原始ID/工具结果均保留，费用87.64元为快照门票+估算交通，
  不是实时旅行报价。源码权重/配置/核心目标不因这个名称纠正而改变。

## 数据EDA追溯补充（2026-12-05）

已从同一冻结本地源重新核对335条决定、100 POI、2400条公开请求、2200条训练/验证token记录及8690个专家工具交换；原北京CSV为10字段。新 [DATA_EDA.md](DATA_EDA.md) 与 `results/data_eda/eda-001/` 保存单位转换例、质量表、来源/构造区分、7组PNG/SVG和输入/代码/图表哈希。来源、版本、许可证和原始数据均未变；没有另行爬取、引入Agent-STAR资产或外部教师数据。

源零价不当缺失/当前免费；100条CRS和逐POI更新时间仍未知。182合格候选中137文化/32自然/13艺术，配额55/32/13带来的选择偏差如实展示。660条负工具响应是专家教学事件，不是模型错误率。26份数据/图产物新目录重建字节相同，17输入及原冻结75文件不变；历史评测身份与模型保持，新增EDA代码属于事后说明版本，不能冒充当时冻结源码。

2026-12-08录制预检继续核验官方/自训权重、SQLite、formal-v1、原冻结75文件与EDA哈希。来源/训练/模型不变，本轮只增加录制手册和应用侧只读预检。Mac录屏操作核对Apple官方说明；本机自带avconvert通过合成音视频转换，未引入新训练依赖、外部LLM或远程GPU。

## 正式报告引用与统计口径复核（2026-12-08）

- 报告继续使用原固定MiniMind代码/权重revision、ChinaTravel-Sandbox revision和CC BY 4.0归属；Agent-STAR只作方法引用，未使用其代码/数据/权重或RL。核对MiniMind固定README与官方权重页、ChinaTravel项目及其论文、Agent-STAR论文的真实题名/作者。HF数据固定页面本轮访问失败，来源信息以原审计的固定dataset card、ZIP和逐成员校验为证，未写成此次重新在线验证成功。
- 报告是已保存数据/训练/评测的事后表达。896个历史test文件和原75个冻结源码/config/锁文件均保持；原始PROJECT_SPEC/课程PDF及两权重哈希未变。新增报告模块和文档不冒充当时冻结执行代码，复现test仍需匹配原commit/归档源码。
- 独立重数E2保存事件：112是全部200任务中的VISIT_COUNT任务发生数，98是最终128失败任务中的数，差额14全为最终正确无解拒绝。旧失败分析字段虽有200的分母说明，其实际计数范围为失败子集；报告明确两个人群，不覆盖原JSON。其他违规同样按全体与失败子集分列。
- 报告图形由固定数据生成；界面截图来自既有真实Live记录，无生成示意截图替代。DOCX采用原生裁切，十个嵌入图逐字节匹配八幅统计/架构图和两张原始截图。输入、生产代码、图和PDF/DOCX哈希保存在`results/report/report-001/`。
- 文档工具仅用于本地离线排版，独立于47包推理、55包Web和11包分析环境：python-docx1.2.0、pypdf6.21.4、Pillow13.0.0、lxml6.1.1；没有改变训练/推理锁或新增模型调用。最终12页逐页检查并核验7个原生脚注与参考来源；签名VeriGuide仍由用户稍后提供。

## 指定代码仓库的上传范围（2026-12-08）

用户明确授权将代码等上传至[tayang-cc/IEMS5726_26fall_tayang](https://github.com/tayang-cc/IEMS5726_26fall_tayang)。原空仓库为公开状态，连接器确认写权限后以Git完整推送历史至`main`；未更改原MiniMind vendor、许可证/归属、训练数据、权重或冻结评测记录。仓库包含项目代码、文档及已有统计/图表/实验记录；原始下载ZIP、生成数据库/任务集、模型/恢复状态和含个人封面的报告仍不入Git。原始模型全部本地备份保持，模型下载发布仍是独立待办。历史扫描的两项匹配核实为测试数据和变量引用，没有检测到实际凭据；扫描摘要见`results/repository/github-001/preflight.json`。
