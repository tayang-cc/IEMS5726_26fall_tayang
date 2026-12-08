# Mac本地应用

自行录制视频请使用 [RECORDING_GUIDE.md](RECORDING_GUIDE.md) 与 [DEMO_SCRIPT.md](DEMO_SCRIPT.md)。2026-12-08已重新启动和预演全部数据视图、Live成功/失败/比较，新增只读预检 `make recording-check RUN_ID=你的新记录名`；新证据在 `results/recording_readiness/recording-001/`，旧验收保留。

P5已通过生产构建、HTTP、真实模型及桌面/手机浏览器验收，证据见
`results/p5_app/acceptance.json`、`http-003/`与`browser-002/`。应用在Mac推理，
不需要AutoDL保持开机；完整独立test成功率及失败局限见EVALUATION.md。

## 环境与安装

主推理环境`.venv`继续保持47包不变。应用单独用`.venv-app`，55包哈希锁在
requirements-app.lock，全部原47包版本由requirements-mac.lock约束；没有CUDA。
前端Node要求`^20.19.0 || >=22.12.0`，当前Node23.11.0/npm10.9.2符合。
Vue3.5.47/Vite8.4.1/plugin-vue6.1.1/vue-tsc3.3.14的版本经npm元数据实查，
TypeScript固定5.9.3以避免直接迁移新主版本；完整安装锁以package-lock.json为准。

首次安装需要网络，以下命令不会训练或连接云卡：

```bash
UV_CACHE_DIR="$PWD/.cache/uv" uv venv --python .venv/bin/python .venv-app
UV_CACHE_DIR="$PWD/.cache/uv" uv pip sync --python .venv-app/bin/python --require-hashes requirements-app.lock
npm --prefix application/frontend ci
make app-build
make app
```

浏览器打开http://127.0.0.1:8000。默认只绑定127.0.0.1，单进程共享模型缓存并串行
执行推理；不使用`--reload`或多个workers以免重复载入/竞争CPU。Ctrl+C停止本地服务。
前端开发可另开`npm --prefix application/frontend run dev`（代理/api到8000），
最终Demo使用构建后的同源页面，不需要开发服务器或CDN。

## 必要资产

- 官方`models/official/minimind3/full_sft_768.pth`与自训最佳权重
  `models/travel/formal-001/checkpoints/group001000_epoch02_batch0000/weights.pth`；
  预期SHA256在MODEL_CARD_FORMAL_001.md和eval_v1.json，加载时严格验证。
- 未修改的vendor MiniMind模型/tokenizer和配置；SQLite
  `data/processed/beijing-100-v1/travel.sqlite`。缺数据时按README执行`make download`
  与`make p1-data`，在干净目标目录运行正式生成器`python -m
  source_code.data_pipeline.generate_formal`重建formal-v1；不要覆盖已冻结数据。
- Replay需要formal-v1公开任务以及`results/p4_test/test-001/`实际trace/metrics；
  Analytics同时读`results/p3_formal/`和P4真实图表。首次模型文件下载和复现安装
  需要网络，准备齐全后的启动、推理、工具、图表和地图均本地完成。
- 四个原始推理/恢复版本必须继续保留，应用只选一个最佳推理文件，不删除其他版本。

## 数据与交互

自然语言解析只提取明确的北京、两个HH:MM、一个人民币预算、2–4数量、偏好及
支持的必访/排除句式。它不是行程规划器；有歧义会提示，用户须核对表单。
提交时后端根据确认后的TaskSpec生成自然语言，避免表单与模型预算/时段不一致。
模型决定工具和ID，执行器保持原始约束；无效计划不展示成已成功路线。

Live请求完整记录至`results/local/app/live-*.json`，含request/spec、原始生成、真实
调用/返回、选定模型SHA256、时延与独立验证。E3保存原始final/assessment和系统修复
是否发生；只能基于已有有效工具结果整理终答，不找替代路线。任务最多5次工具、
6次assistant、1536新token；超时在生成边界检查。首次加载/预热不计任务计时。

Arena Replay是冻结评测回放；Live Compare真实顺序运行两模型。两者都有明确标签，
不能将Replay宣称现场推理。Dataset/Analytics读取真实记录；静态快照/未核实零价/
估算交通贯穿页面。地图为离线SVG投影示意，不请求瓦片或宣称CRS/导航精度。

## 验证入口

```bash
.venv-app/bin/python -m unittest application.backend.test_requests -v
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/dataset/stats
```

构建使用vue-tsc和Vite；实际HTTP/模型及浏览器证据已保存。首次FastAPI原生遥测
与安装的OpenTelemetry logger签名不兼容，已按实际源码支持配置关闭不使用的原生
telemetry；`/api/metrics`仍返回真实项目记录。首次Vite绝对图表路径导入错误也有
记录，已改为动态API地址。原47包未改。

初始示例特意选择已现场验证成功的三景点文化请求：300元、09:00–18:00，模型实际
选择故宫博物院、中国国家博物馆、颐和园，总快照/估算费用87.64元、13:44结束。
另一个两景点请求失败已保留；初始例子不代表平均质量。相同输入的官方失败也真实
保存，未用专家替换。桌面1440px/手机390px均无页面JS错误、HTTP错误或水平溢出。

验收使用`application.backend.offline_server`阻断该Python进程外部socket/DNS，
并通过控制探针确认阻断生效；模型/HTTP/页面流程照常工作。页面网络日志只出现
localhost及内联data资源。它不是OS全局断网审计。浏览器连接器超时后，使用独立
临时profile的本机Chrome158和实际调试协议完成点击/截图，个人浏览器会话不参与。

用户已于2026-12-08明确授权并完成向[指定GitHub仓库](https://github.com/tayang-cc/IEMS5726_26fall_tayang)的源码推送。本次上传包含Git跟踪的代码、文档与实验记录；模型/恢复状态、个人报告和视频仍留在本地，没有代提交课程。克隆仓库后仍需按上述说明准备外部资产，不能将源码上传当作自训模型已发布。
