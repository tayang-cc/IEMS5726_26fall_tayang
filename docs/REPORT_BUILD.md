# 正式报告：文件、复现与验收

日期：2026-12-08（Asia/Shanghai）。正式英文正文已完成，12页、10幅图/截图、10张表、7个原生脚注和11项参考资料。正文重点是数据来源、预处理、表示、EDA、SFT和独立评估，同时包含架构、真实UI、4个已解决挑战及未解决的局限。

## 本机交付文件

- `output/report/report-001/MiniMind_Travel_Report.pdf`：正式报告正文。
- `output/report/report-001/MiniMind_Travel_Report.docx`：对应可编辑文件，使用原生标题/表格/脚注和原图裁切。
- `results/report/report-001/`：不含封面身份明文的图、来源/输出哈希和核验记录。

封面按用户提供的真实姓名/学号填写，不写组号。身份JSON在`results/local/report_identity.json`，仅接受`name`、`student_id`等本地字段；该文件和含个人信息的交付文档均忽略Git。用户确认没有额外工具披露规定；报告保留真实方法、模型/数据归属与论文引用。真实签名VeriGuide回执由用户稍后提供，当前未附，未代签或生成回执，也未办理课程提交。

## 实际输入与结果口径

采集模块读取原固定数据EDA、正式训练CSV/metrics、冻结test保存的200条E2轨迹和既有UI截图，不运行模型，不读取隔离test oracle。896个历史test产物、原75个冻结源码/config/锁文件、两权重及项目原件均核验哈希。模型、数据、模板、controller和历史成绩不变。

旧`failure_analysis.json`中约束违规字段实际统计最终失败任务子集。报告重新区分：全部200任务中112条曾遇到VISIT_COUNT；最终128失败任务中98条曾遇到；另14条最终为正确无解拒绝。时间/开闭园/预算等同样分列，均为非互斥发生数，不能替代最终失败率。旧JSON保持原字节。

E2仍为可行49/170、正确拒绝23/30、全部72/200；E3只改善3个拒绝，无新增可行路线。训练219.48秒及6.56 GiB峰值有真实记录，完整租用账单未知。报告没有用低NLL或选中的成功截图代替独立任务准确率。

## 构建入口

在项目根目录顺序执行，每一步成功后再执行下一步。`DOC_PYTHON`应指向独立文档环境的Python：python-docx1.2.0、pypdf6.21.4、Pillow13.0.0、lxml6.1.1。本次使用已安装的本机文档工具环境；没有向推理/Web/分析环境添加这些包或改动原锁。统计图使用原`.venv-analysis`的Matplotlib3.10.1/NumPy1.26.4。

```bash
.venv/bin/python -m source_code.reporting.collect --work results/local/report-build-001
MPLCONFIGDIR=.cache/matplotlib .venv-analysis/bin/python -m source_code.reporting.plot_figures --work results/local/report-build-001
"$DOC_PYTHON" -m source_code.reporting.build_report --work results/local/report-build-001 --output output/report/report-001 --identity results/local/report_identity.json
```

采集输出`report_data.json`，绘图输出8组PNG/SVG和图清单，排版输出DOCX及文档清单。图和输入哈希不匹配时拒绝构建。个人身份JSON需要用户提供真实信息，不在共享源码中预填。重建正文内容不保证DOCX/PDF容器时间戳逐字节相同；本次实际输出哈希见`structural_checks.json`。

DOCX需通过本地LibreOffice导出PDF，再将渲染出的最终PDF保存到上述交付目录。本次使用LibreOfficeDev26.8.0.0.alpha0（AARCH64），最终渲染在`results/local/report-build-001/rendered-final/`，12张`page-N.png`均已逐页查看；末次补写Mac实测硬件后，第7页重新查看，其余11页与已查看页面的图像哈希一致。其他机器需有Times New Roman和中文字体，并重新检查分页、字体、脚注和裁切。可用本机文档渲染工具的`render_docx.py --emit_pdf`生成PDF与逐页PNG，或在已配置LibreOffice的机器使用其PDF导出功能。

导出后执行结构/文字核验：

```bash
"$DOC_PYTHON" -m source_code.reporting.verify --work results/local/report-build-001 --output output/report/report-001 --identity results/local/report_identity.json --evidence results/report/report-001/structural_checks.json
```

自动核验涵盖输入/生产代码/输出哈希、12页及防孤立续页、封面身份/无组号、10表/10图、7个原生脚注引用和定义、十个嵌入图与原图匹配、关键结果及术语/占位文本扫描。它不能代替视觉审阅；最终逐页检查另记`acceptance.json`，包含本次所查看页面的哈希。

## 已完成与剩余范围

报告正文及可编辑版已完成；7个原生脚注检查通过，最终PDF12页全部查看，没有文字/坐标标签截断、表格溢出、缺字或孤立续页。截图是原实际应用记录的裁切，明确LIVE，正文同时说明真实失败与整体分母。

签名VeriGuide回执待用户提供后附上。模型外部链接、课程源码ZIP/干净解压复现、最终演示视频及Blackboard提交仍是独立未完成项，见[SUBMISSION_AUDIT.md](SUBMISSION_AUDIT.md)。无需开启AutoDL或追加训练来完成这些报告工作。
