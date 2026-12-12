# 发布与维护说明

公开体验地址为 [课序 · 高校课程任务统一管理平台](https://campus-course-task-hub.zhen475869.chatgpt.site/)。浏览器演示使用去除教师姓名等字段的班级任务和按时间汇总的考表数据。访客只写入自己的浏览器，不提交到学校或 Python 主程序。完整项目和报告在 [GitHub](https://github.com/zhen475869-bit/course-task-hub) 的 main 分支。

## Python 三端

按 README 启动 src/app.py。浏览器窗口连接到同一个 Streamlit 实例才能通过 SQLite 协同。容器若无持久卷，重建时可能清空运行记录。不要在公开服务器收集真实学号、成绩、对话、邮箱或密码。演示账号不承担权限认证。

旧的 Streamlit Community Cloud 链接出现连续跳转。重新启用前应先确认仓库、分支、入口 src/app.py、Python 3.13、依赖与公开访问设置。验收时用未登录窗口打开并实际进入学生工作台，仅有重定向状态码不能证明运行正常。

## 更新资料

1. 运行 python src/run_all.py 及 python -m unittest discover -s tests -v，核对基准、数据源、提醒和角色流转。
2. 对受影响页面重新截图，检查 report.md 图文，关闭 Word 后运行 python src/build_report.py。检查 PDF 和 Word 分页。
3. 将新的无声实录放在 delivery/screen.mp4，同步调整 narration.json 的时间点。执行 python delivery/build.py 更新交付包。提交助手从工程快照生成最终压缩包，不读取当前目录的私人文件。
4. 只提交产品与非私人样例，重新解压下载包复现。本人录音、对话截图和正式提交 ZIP 不推送公开仓库。
