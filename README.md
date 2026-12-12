# 高校课程任务统一管理平台

中南财经政法大学《大数据分析语言 Python》期末课程设计。程序聚合校内考试拟安排与课程任务，提供学生、教师、管理员三个演示身份。原型无教务写入权限。请勿使用真实账号、成绩及邮箱。

[公开演示页](https://campus-course-task-hub.zhen475869.chatgpt.site/) 支持本浏览器内的简化流程。完整 Python 程序按下述方式本地运行。

## 启动

建议使用 64 位 Python 3.13。Windows 安装 Python 后解压到可写目录，双击「启动平台.cmd」。首次启动要联网下载依赖，后续本地查看数据与分析不需要密钥。也可在工程根目录运行以下命令。

```bash
python -m pip install -r requirements.txt
python -m streamlit run src/app.py
```

浏览器打开终端给出的本地地址。不要直接双击 app_round6.py。系统需支持中文字体，Windows 推荐微软雅黑，Linux 推荐 Noto Sans CJK SC。图表缺字时请先安装中文字体并重启。

## 快速验收

1. 点「演示登录 · 学生端」，从班级任务筛选勾选「排除模拟样例」。初始清单从 48 条缩小到 6 条考表拟安排和 1 条体育部通知。切到分析，先看个人基准，再点「去除边界样例」。冲突提示由 7 条变为 1 条。展开对照表，比较七日与全期峰值。
2. 另开两个窗口，分别用教师、管理员演示登录。管理员向默认班级和何老师分派一条有未来期限的任务。教师进入「我的课程任务」确认发布。也可在教师页直接发布，或从「批量导入」下载中文空白模板，另存为 UTF-8 CSV。程序校验班级课程及必填项，保留英文表头兼容。
3. 学生点「刷新任务与通知」，在班级任务筛选中确认参与。教师刷新后查看名单，登记一个测试分值。学生申请复查，教师答复。尝试改期和撤销，查看任务版本及通知是否随之变化。
4. 学生只看本班记录，管理员导出全校基准和按时段汇总的工作簿。Excel 和日历只包含导出时的快照。切换未配置的学期应看到空状态。

日常模式按电脑时间筛选，云端优先使用浏览器时区。历史任务在筛选页可查。打开「实验复现时间」后，时钟固定为 2026 年 12 月 10 日 09:00，暂停新增临期通知。命令行分析另固定在 12 月 8 日 12:00，避免重跑时改变历史结果。

## 从原始文件复算

```bash
python src/run_all.py
python -m unittest discover -s tests -v
```

第一条命令从 data/raw 的 PDF 和 XLSX 开始重建处理表及图表，输出到 data/processed 和 outputs。第二条命令使用隔离的临时数据库并禁用真实邮件，覆盖学生 9 页、教师 6 页、管理员 9 页及业务流转。若仅核对现有结果，执行 `python src/verify.py`。

| 数据 | 可核查的结果 |
|---|---|
| real_exams.csv | 930 场、17 个开课单位、211 个课程代码 |
| all_tasks.csv | 1167 条，含 237 条程序补充记录 |
| personal_tasks.csv | 20 条，7 条提示，七日峰值 1.2，预警阈值 0.5 |
| personal_tasks_demo.csv | 36 条生成任务，独立于个人基准 |
| case_comparison.csv | 去掉两条压力测试后 18 条任务、1 条提示，窗口峰值 0.2588，全期峰值 0.6 |
| validation_results.json | 15 项边界检查与参数敏感性结果 |

## 模块

- app.py 启动 app_round6.py。class_view.py 读取班级与课程，hub_store.py 以 SQLite 事务保存任务、版本、确认、复查和通知。
- parse_official.py 与 parse_course_catalog.py 解析原件。generate_mock.py、merge_tasks.py、personal_view.py、personal_demo.py 分别负责补充样例、合表和两种个人视图。
- conflict.py 判断冲突，time_weight.py 只决定严重程度。workload.py 按日求和，insights.py 重算对照组，reminder.py 计算紧急度，wrongbook.py 按预设标签推荐练习。
- exporter.py 与 calendar_export.py 导出 Excel、日历。notify.py 处理可选邮件，未配置时只使用站内通知。
- analyze.py、major_samples.py、validation_suite.py 和 figures.py 生成结果，verify.py 核验基准。报告原稿为 report.md，可选运行 `python src/build_report.py` 生成 Word，系统安装 LibreOffice 且能调用 soffice 时同时导出 PDF。请先关闭 Word。
- 以本项目三角色交互、体育通知规则、个人样本对照和版本流转为课程业务实现。使用的第三方框架与库列在 requirements.txt。程序运行截图见 outputs/figures/live_*.png。

## 使用边界

任务和确认数据存放在当前实例的 data/processed/course_hub.sqlite3。请在可写目录运行。不同浏览器连接同一实例才能共享记录。注册身份仅保存在当前会话，正式部署前需要学校身份认证、授权名单及持久化环境。成绩流程只供本地演练，禁止填入真实信息。云端临时磁盘重启后不保证保存。

模拟样例不产生临期站内消息。默认只生成站内通知，未设置邮件服务时没有邮件送达。仅限受信任的本地环境可用环境变量 HUB_LOCAL_SMTP=1 开放设置，配置保存在本机 smtp_config.json。勿在公开实例输入密钥。错题默认使用本地规则，不依赖外部模型。教师通过原平台完成正式判卷，系统不代替考试、报名、监考或提交。

体育通知的 12 月 13 日代表开放日期，零点只作日期占位。其余平台的演示时间不得用作真实考试提醒。实际安排以学校和任课教师的最新通知为准。
