# 高校课程任务统一管理平台

> **源码仓库：** https://github.com/zhen475869-bit/course-task-hub
> **在线演示：** https://course-task-hub-app-bpm2y3tagxqxmlw83njwzh.streamlit.app （Streamlit Community Cloud 公网部署，打开即用，无需安装环境）。演示账号：学生端 刘梦真/202521180157，教师端 何老师/T2026001，管理员端 系统管理员/A2026001。

把散落在多个平台的考试、作业、练习、视频任务聚合到一个入口，提供冲突检测、负荷预警、提醒分级与错因归因。ROUND6 已重构为学生端、教师端、管理员端三角色体系：学生使用全校任务与个人课程双视图，教师从统一清单发布或确认任务，管理员配置学年学期并完成多层级分派。

## 1. 环境要求

- Python 3.13（本次完整回归解释器自报版本：3.13.14）
- 依赖见 `requirements.txt`

`requirements.txt` 已按本次完整回归环境锁定精确版本。托管解释器所在目录名虽然包含 3.13.12，但执行 `python --version` 实际自报 **Python 3.13.14**，本文以可执行文件自报为准。`reportlab` 用于离线导出 PDF，`websockets` 仅用于本地 Chromium 调试协议截图。

## 2. 安装依赖

在工程根目录执行：

```bash
pip install -r requirements.txt
```

## 3. 一键运行

### 3.1 命令行分析（先跑这个）

```bash
python src/parse_official.py
python src/parse_course_catalog.py
python src/generate_mock.py
python src/merge_tasks.py
python src/personal_demo.py
python src/analyze.py
```

执行后会：
1. 解析 `data/raw/` 下的官方考试 PDF，生成 `data/processed/real_exams.csv`
2. 解析年度选课 XLSX，生成 `data/processed/course_catalog_2026_2027.csv`
3. 生成模拟任务并合并为 `data/processed/all_tasks.csv`
4. 生成不含姓名、学号、成绩的个人课程与任务示范 CSV
5. 运行四个分析内核，输出 `outputs/analysis_results.json` 与 `outputs/figures/` 下的图表

一键运行全部数据与验证步骤，再导出 PDF：

```bash
python src/run_all.py
python src/export_pdf.py
```

`run_all.py` 的七步顺序及产物如下；任一步返回非零退出码都会立即中止：

| 步骤 | 脚本 | 作用 | 关键产物 |
| :---: | :--- | :--- | :--- |
| 1 | `parse_official.py` | 解析 23 页官方考表 | `real_exams.csv` |
| 2 | `generate_mock.py` | 固定种子生成模拟任务 | `mock_tasks.csv` |
| 3 | `merge_tasks.py` | 对齐 15 字段并合并 | `all_tasks.csv` |
| 4 | `personal_view.py` | 生成 20 条冻结个人任务 | `personal_tasks.csv` |
| 5 | `analyze.py` | 运行四内核并绘图 | `analysis_results.json` 与图表 |
| 6 | `major_samples.py` | 覆盖优先与五种子实验 | `major_adaptation.json` |
| 7 | `validation_suite.py` | 参数网格与 15 项边界回归 | `validation_results.json` |

界面使用的 14 门脱敏课程与 36 条示范任务可单独重建：

```bash
python src/parse_course_catalog.py
python src/personal_demo.py
```

### 3.1.1 多专业增强验证与边界回归（已纳入主流程）

`major_samples.py` 采用覆盖优先抽样，主样本覆盖 17/17 个开课单位，并用 5 个固定种子运行冲突、负荷与提醒内核；输出按任务量归一化的冲突率、样本量和最小—最大范围。`validation_suite.py` 运行参数网格和 15 个边界用例，并在独立错题域回归错因内核。两者均不修改个人视图和既有参数。

```bash
python src/major_samples.py
python src/validation_suite.py
```

产出：`data/processed/course_catalog.csv`、`data/processed/major_samples.csv`、
`outputs/major_adaptation.json`、`outputs/validation_results.json`、`outputs/figures/major_load_compare.png`。
字段体系与脱敏说明见 `data/schema/course_schema.md`。

### 3.2 启动管理台界面

```bash
streamlit run src/app.py
```

浏览器打开提示的本地地址（默认 http://localhost:8501）。启动页先选择学生端、教师端或管理员端，进入后可在侧边栏切换学年学期与角色。

三角色结构如下：

- 学生端：首页包含“全校任务视图”和“我的课程（示范）”；侧边栏提供任务日历、学科清单、今日待办、我的课程、成绩与复查、错题本、分析。
- 教师端：统一查看所授课程任务，支持预设或自定义任务类型、单条发布、CSV 批量导入、确认或编辑管理员分派。
- 管理员端：维护年份课程文件，创建分派任务并查看“已分派 → 已发布 → 已截止”状态；用户管理为明确标注的预留入口。

当前默认学期为“2026-2027 学年第一学期”。另两个入口用于验证空状态，未配置时会提示到管理员端补充课程清单。

管理员新增学期时，学年格式为 `YYYY-YYYY`，课程文件只接受工程目录内相对路径，或从页面上传 CSV/XLSX。当前角色、年份、分派和教师自建任务保存在 Streamlit Session State，刷新或新会话会重置；这是流程原型，不是生产级账号和持久化后台。

### 3.3 重截五张真实运行界面

先在一个终端启动固定截图端口：

```bash
streamlit run src/app.py --server.port 8765 --server.headless true
```

再在另一个终端执行：

```bash
python src/capture_ui.py
```

脚本会覆盖 `outputs/figures/` 下的 `ui_login.png`、`ui_student_home.png`、`ui_student_mycourses.png`、`ui_teacher_home.png`、`ui_admin_home.png`。它只截本地项目页面，不生成 `ai_log.md` 的对话截图；后者必须由作者本人从真实会话补入。

### 3.4 导出报告 PDF

```bash
python src/export_pdf.py
```

导出器读取 `report.md` 与其中 11 个相对图片路径，应用中文字体候选链、四级标题字号、宋体小四正文、23 磅行距、首行缩进及图表题注规则。若系统无法注册中文字体会直接报错；可通过 `CN_FONT_FILE` 指定中文 TrueType 字体文件。

## 4. 目录说明

| 路径 | 作用 |
| :--- | :--- |
| `src/config.py` | 全局配置、路径常量、权重与阈值 |
| `src/data_model.py` | 统一任务数据模型 |
| `src/parse_official.py` | 解析官方考试 PDF |
| `src/parse_course_catalog.py` | 解析年度选课 XLSX，生成课程目录 |
| `src/personal_demo.py` | 生成脱敏个人课程清单与固定种子任务示范 |
| `src/generate_mock.py` | 按规则生成模拟任务 |
| `src/merge_tasks.py` | 合并真实与模拟任务 |
| `src/conflict.py` | 冲突检测内核 |
| `src/workload.py` | 负荷建模内核 |
| `src/reminder.py` | 提醒分级内核 |
| `src/wrongbook.py` | 错因归因内核 |
| `src/analyze.py` | 命令行分析主入口 |
| `src/app.py` | Streamlit 启动入口 |
| `src/app_round6.py` | 三角色界面、年份配置与多层级任务流 |
| `src/capture_ui.py` | 用本机 Chrome/Edge 调试协议生成五张真实界面截图 |
| `src/major_samples.py` | 覆盖优先、多种子、归一化的多专业增强验证（已入主流程） |
| `src/validation_suite.py` | 参数敏感性与四内核边界回归（失败时非零退出） |
| `src/run_all.py` | 七步主流程编排，子步骤失败即中止 |
| `src/export_pdf.py` | 按中文论文版式把 `report.md` 导出为 `report.pdf` |
| `data/raw/` | 官方原始 PDF |
| `data/schema/` | 课程字段体系与脱敏说明（B 类资料，仅字段结构） |
| `data/processed/` | 清洗后的 CSV，含 `course_catalog.csv` / `major_samples.csv` |
| `outputs/` | 分析结果与图表，含 `major_adaptation.json` |

当前构建脚本只刷新 `学号待替换_姓名待替换_课程任务统一管理平台` 交付文件夹，不自动删除文件，也不生成 zip。提交前应由本人按课程要求替换学号与姓名；如最终明确要求压缩，再由本人从该文件夹生成规定名称的压缩包。

## 5. 大模型接口（可选）

错因归因默认走本地规则，完全离线可复现。如需启用真实大模型增强，设置环境变量：

```bash
set WRONGBOOK_LLM=1
set LLM_API_KEY=你的密钥
set LLM_BASE_URL=接口地址
set LLM_MODEL=模型名
```

未设置或接口异常时自动降级为本地规则，不影响程序运行。密钥不要写入任何代码或文档。

## 6. 数据说明

- 真实数据：本科生院《2026-2027学年第一学期本科期末考试时间拟安排表》PDF，23 页；以及 `data/raw/2026-2027选课课程表.xlsx` 的年度课程目录。
- 模拟数据：按明确规则与固定随机种子生成，报告 `report.md` 中说明假设与局限。
- 个人示范：`personal_courses_demo.csv` 仅保存课程名、开课单位、课程代码、学分和学期；`personal_tasks_demo.csv` 为固定种子任务，不代表正式考试安排。
- 字段体系：来自本人提供的培养管理/执行计划/样例周课表截图，**只抽字段结构、脱敏**，不含姓名、学号、成绩等个人信息；学分/学时/考核方式/课程性质为程序化模拟属性，不代表真实培养方案。
- 全部读写使用相对路径，解压后可直接运行。

## 7. 在线 Demo 与部署

本地启动命令：

```bash
streamlit run src/app.py
```

Streamlit 是 Python 服务端应用，不能直接部署到只支持静态文件的 GitHub Pages。推荐使用“GitHub 仓库存源码 + Streamlit Community Cloud 托管在线 Demo”的方式，云端入口为 `src/app.py`。

当前部署状态：**已备好 Git 仓库配置、依赖、Streamlit 主题、部署文档与推送脚本，待作者本人授权推送与上线**。尚未创建 GitHub 远程仓库，尚未推送，也尚未生成在线 Demo 地址。完整步骤见 `DEPLOY.md`；`push_to_github.ps1` 只供作者授权后执行，本轮未运行登录或推送命令。
