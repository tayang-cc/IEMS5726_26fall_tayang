# 自行录制演示视频：操作手册

检查日期：2026-12-08（Asia/Shanghai）。**本机技术材料可录制；最终视频尚未录制。** 无需重开AutoDL或训练。组号/成员信息、录屏/麦克风授权、声音与最终成片仍需你亲自确认。

讲解词与按分钟操作见 [DEMO_SCRIPT.md](DEMO_SCRIPT.md)。数据深入解释见 [DATA_EDA.md](DATA_EDA.md)。本轮真实检查保存于 `results/recording_readiness/recording-001/`，浏览器截图在 `results/p5_app/browser-005/`。旧P3/P4/P5证据不覆盖。

## 1. 课程视频要求

根据根目录课程PDF第3–5、13页：

- 视频不超过10分钟，格式MP4/M4A；本项目有界面展示，准备**MP4**。
- 文件名用实际组号，例如`Group01.mp4`；本文的`GroupX`仅为待替换占位符。
- **超过一半时长用于实际产品演示并配合讲解**，不要以报告或幻灯片代替操作。
- 内容覆盖问题、数据科学流程、产品实际使用与技术挑战。
- 视频单独提交到Blackboard的Course Project入口，不放进源码ZIP。提交操作由你完成。

建议成片8分30秒左右；脚本中0:35–7:25安排6分50秒在实际应用内操作。这个时间表是录制计划，不是已经测量的视频时长，录完仍要核对。

## 2. 现有材料与本次实测

| 录制需要 | 状态 / 事实 |
|---|---|
| 本地网页与后端 | 已重新启动并通过HTTP；入口 `http://127.0.0.1:8000` |
| 官方与自训权重 | 两个推理文件在本机，SHA256与冻结配置一致；所有历史训练版本继续保留 |
| 数据与原生协议 | 100 POI SQLite、固定tokenizer/模板、formal-v1与来源记录齐全 |
| Live成功案例 | 北京、300元、09:00–18:00、3点、culture、无必访/排除；实际有效，87.64元，13:44结束 |
| Live失败案例 | 相同条件改2点；实际发生VISIT_COUNT，最终CALL_LIMIT/INVALID_FINAL_JSON |
| 同输入模型比较 | 官方与SFT真实顺序推理已重演；本例官方无效、SFT有效，不代表所有请求 |
| 已保存Replay | 200任务可选；`task-097cdac286e54f06`可展示官方失败/SFT成功，标签必须保持REPLAY |
| 数据EDA | 三个视图、7组可下载SVG，来源/清洗/字段转换/请求/工具/token/mask均可展示 |
| 训练与独立评测 | 原训练曲线、E0–E3指标与CPU延迟图可展示；独立test没有重跑 |
| 浏览器 | 本轮桌面1440px/手机390px操作通过，无页面JS异常/HTTP错误/意外外部页面请求 |
| MP4导出 | 系统avconvert可用；用2秒合成色块/音调MOV实测导出MP4，保留1视频+1音频轨；不是项目演示录像 |
| 你自己的声音、录屏权限 | **未代你开启或测试**，正式录制前亲自试录并回听 |

应用依赖仍为原55包，实际运行的venv Python为3.12.16，原47包模型依赖版本不改。本次未更新模型依赖或改写训练时的环境记录。

## 3. 开始前的启动与预检

如果现在页面已能打开，无需重复启动。以后关闭服务或重启Mac后，在终端A运行：

```bash
cd /Users/tayang/Downloads/term1/IEMS5726/light-travel
make app
```

保持终端A运行。浏览器打开 `http://127.0.0.1:8000`。在终端B做轻量预检：

```bash
cd /Users/tayang/Downloads/term1/IEMS5726/light-travel
make recording-check RUN_ID=recording-take-01
```

成功应输出`TECHNICAL_READY`。它只检查资产哈希、冻结证据和本机GET接口，不生成路线、不训练、不录像。输出存在时改用新的RUN_ID，保留历史。若连接被拒绝，先启动终端A；若端口占用且页面正常，保留现有服务即可。

录制前自己点一次默认Planner和Arena的Live Compare，让两模型加载完成；然后刷新页面，以干净的Planner开始。刷新只重置前端，后端模型缓存保留。不要在录制前运行`make p4-run`、重建数据或启动任何训练命令。

## 4. 录屏与声音

1. 把本机Demo单独放在录制窗口；按需放大浏览器，确保录制后字段、图注和模型标签可读。图太小时可以打开本机SVG文件放大，明确说这是对应数据图。
2. 打开勿扰模式，隐藏终端、聊天窗口、SSH凭据等无关内容；讲稿放在不被录制的位置。
3. Mac按`Shift + Command + 5`，选择录制屏幕或选定区域；在Options选择保存位置、麦克风，可启用鼠标点击显示。**必须实际选中有声麦克风**，不能仅凭录屏画面正常判断有声音。
4. 先录20–30秒：说一句话、输入需求、点一次按钮、停录。打开短片回听音量，检查文字、画面区域和声音是否完整，再开始正式版本。
5. 录制结束用菜单栏停止按钮，或`Command + Control + Esc`。保留原始MOV，后面另存MP4。

录屏操作依据 [Apple官方说明](https://support.apple.com/en-us/102618)。本次没有替你录制屏幕视频或采集麦克风；界面截图来自隔离测试浏览器，合成导出测试只含人工色块和音调。

## 5. 三个可直接操作的案例

### A. 成功：先展示真实SFT，再展示费用与工具

Planner输入：

```text
我想在北京玩一天，09:00到18:00，预算300元，喜欢历史文化。安排3个景点。
```

点击`Apply explicit fields`。检查Budget=300、Attractions=3 stops、Start=09:00、Finish by=18:00、仅Culture勾选、Must include为空、Exclude无选择、模型`Travel-SFT · formal-001`。点击`Generate a real plan`。

本轮实测：故宫博物院→中国国家博物馆→颐和园，门票30元+估算交通57.64元=87.64元，13:44结束。依次展示：LIVE标签→地图示意→行程时段→费用→约束勾选→`Actual tool activity`。展开一个search和一个create事件，指明参数/返回是真实执行记录。一次选择性演示成功，不声称一般请求都成功；实际结果若不同，按页面解释并保留。

### B. 失败：说明系统不会把无效输出当成功

把Attractions改2 stops。自然语言也改为“安排2个景点”，再次Apply并检查表单后生成。

本轮实测：`Incomplete / invalid`；最终`INVALID_FINAL_JSON`、终止`CALL_LIMIT`。展开第一次失败的create_itinerary，实际内层错误为`CONSTRAINT_VIOLATION`，其中violations含`VISIT_COUNT`；随后重复调用也有`REPEATED_CALL`。区分“中间工具违规”和“最终输出错误”，不要只念其中一个当全部原因。

结束后**恢复3 stops并同步自然语言**，确认其余字段与案例A相同，供Arena同输入比较。

### C. 模型对比：Live与Replay二选一，标签明确

点`Model Arena`→`Compare live with Planner inputs`。它使用刚才Planner的确认字段，顺序跑官方和自训模型。查看两张卡的`LIVE`、同一`Request used`、有效/无效结果和实际工具活动。上方仍保留回放选择器，它只在点击Load replay时使用；本次Live请求以结果卡的Request used为准。本轮默认3点请求官方`INVALID_TOOL_JSON`后无效，SFT有效；现场耗时按当时页面说，不把本次约2秒/5秒当独立test平均值。

如需展示已保存结果，在`Choose a recorded task`找到`task-097cdac286e54f06`并点`Load replay`。明确说“这是冻结测试的已保存回放”，保持REPLAY标签；不要称为本次现场生成。不要把SFT + system finalization说成纯SFT，也不需要默认打开E3。

## 6. 数据与实验的页面顺序

在`Data & Experiments`中：

1. `Source & processing`：源快照/合成数据区分；颐和园真实源行转换；滚动到335→247→182→100与POI图。过滤主要是范围/配额，不是清除235条坏数据。
2. `Requests & tools`：2000/200/200、组数86/29/18、test SFT=0；预算/2–4点分布；8690工具交换中的660负响应是专家教学数据。
3. `Training representation`：真实训练需求、2394文本+678 padding、346目标、mask图；解释只有assistant正文/EOS参与监督。
4. 继续向下：1000更新的实际loss、E0–E3表、成功率/延迟图。读**49/170可行成功、23/30正确拒绝**，不要把709845监督tokens或0.019的NLL当规划准确率。E3拒绝26/30，路线成功仍49/170。

可以按脚本先看数据、再Live、最后回到训练/实验图；不必逐张念完7图，也不要在录制过程中重新生成图或重跑完整test。

## 7. 保存MP4与成片检查

macOS原生录屏通常得到MOV。**改扩展名不能代替格式转换。** 保留原件，将它另存/复制为项目的`output/video/raw.mov`，把GroupX换为真实组号后执行：

```bash
mkdir -p output/video
/usr/bin/avconvert --source "output/video/raw.mov" --preset Preset1920x1080 --output "output/video/GroupX.mp4"
```

相对路径在项目根目录执行；先把录制原件放到raw.mov，不要把合成测试文件拿来提交。命令不带`--replace`，已有MP4时换新文件名，避免覆盖。该preset不会强制把低分辨率素材变清晰；录制时就应保证文字可读。

用QuickTime打开最终MP4，从开头到结尾完整回看，打开影片检查器查看信息，并确认：

- [ ] 真正的MP4，有画面与讲解音轨，文件名为实际Group编号。
- [ ] 时长≤10分钟；超过一半为真实应用操作和演示。
- [ ] 开头说明组号/成员与项目目的，没有占位组名或未解释的缩写。
- [ ] 至少一个Live成功案例、一个真实失败、模型对比、数据流程/EDA和独立评测成绩。
- [ ] LIVE/REPLAY标签、静态快照、未核实零价、估算交通和合成数据边界讲清楚。
- [ ] 没有音量过低、切掉按钮/结果、字太小、通知弹窗、长时间无讲解等待或暴露凭据。
- [ ] 原始MOV与最终MP4各保留一份；视频单独上传，不进入源码ZIP。

组号、声音/录屏权限与最终视频尚不能由本机技术预检替你确认；做完上述短片和成片检查才算视频本身准备完成。模型下载链接、正式报告、源码ZIP和VeriGuide属于其他提交项，仍需另行完成，不妨碍现在录视频。
