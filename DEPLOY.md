# GitHub 与 Streamlit Community Cloud 部署指南

## 当前状态

本工程已完成 Git 仓库、本地依赖、Streamlit 入口和推送脚本准备，当前状态为：**待作者本人授权推送与上线**。尚未创建 GitHub 远程仓库，尚未推送代码，也尚未在 Streamlit Community Cloud 发布在线 Demo。

Streamlit 是 Python 服务端应用；GitHub Pages 只能托管静态文件，不能直接运行本项目。正确路径是用 GitHub 仓库存放源码，再由 Streamlit Community Cloud 拉取仓库并运行 `src/app.py`。

## 方式一：命令行推送并连接 Streamlit Community Cloud（推荐）

### 1. 安装并检查 GitHub CLI

Windows PowerShell 执行：

```powershell
winget install --id GitHub.cli
gh --version
```

截图位置：保留 `gh --version` 成功输出，证明 GitHub CLI 已安装。

### 2. 由作者本人登录 GitHub

```powershell
gh auth login
gh auth status
```

按提示选择 `GitHub.com`、`HTTPS` 和浏览器登录。登录属于作者账号授权，本工程不会自动代填凭据。

截图位置：保留 `gh auth status` 中已登录账号；公开截图前遮住令牌、邮箱等敏感信息。

### 3. 创建公开仓库并首次推送

在工程根目录执行：

```powershell
gh repo create course-task-hub --public --source=. --push
```

仓库名如已占用，可先在 GitHub 修改名称，再把命令中的 `course-task-hub` 同步替换。也可以在确认脚本内容后执行：

```powershell
.\push_to_github.ps1
```

脚本会检查 `git`、`gh` 和登录状态；没有授权时会停止，不会绕过登录。若本地已有 `origin`，脚本只推送当前分支，不会再创建仓库。

截图位置：保留 GitHub 仓库首页，确认 `src/app.py`、`requirements.txt`、`data/` 和 `.streamlit/config.toml` 已出现。

### 4. 在 Streamlit Community Cloud 发布

1. 浏览器打开 [Streamlit Community Cloud](https://share.streamlit.io/) 并使用 GitHub 登录。
2. 点击“Create app”或“New app”。
3. 选择刚创建的仓库、默认分支 `main`。
4. Main file path 填写 `src/app.py`。
5. 如页面要求 Python 版本，选择与项目兼容的 Python 3.13；无该选项时使用平台默认版本并查看构建日志。
6. 点击“Deploy”，等待依赖安装和服务启动。
7. 打开生成的网址，依次检查学生端、教师端和管理员端入口。

截图位置：保留部署配置页、构建成功页和在线首页；不要把令牌或私有账号信息纳入截图。

### 5. 上线后核对

- 首页能打开，侧边栏可切换角色。
- 学生端能读取仓库内 `data/processed/` 的已生成数据。
- 页面没有绝对路径错误，日志没有缺少文件或依赖提示。
- GitHub 仓库 About 区可填写 Streamlit Demo 地址。

## 方式二：GitHub 网页上传后连接 Streamlit Community Cloud

1. 登录 GitHub，点击“New repository”。
2. Repository name 填 `course-task-hub`，选择 Public，不勾选自动生成 README、`.gitignore` 或 License，创建仓库。
3. 在仓库页点击“uploading an existing file”，上传工程文件。必须包含 `src/`、`data/`、`outputs/`、`.streamlit/config.toml`、`requirements.txt` 和 `README.md`；不得上传 `.streamlit/secrets.toml`、缓存、日志或临时目录。
4. 提交上传后，按方式一第 4 步连接 Streamlit Community Cloud，入口仍填 `src/app.py`。

网页上传不适合大量文件或后续频繁更新，长期维护仍建议使用 Git 与 `gh`。

## 更新在线版本

本地修改并验证后执行：

```powershell
git add -A
git commit -m "更新应用与报告"
git push
```

Streamlit Community Cloud 通常会在仓库更新后自动重新部署。推送前必须确认没有密钥、个人账号信息或本地绝对路径进入提交。

## 授权边界

当前仅完成部署准备。GitHub 登录、远程仓库创建、代码推送和 Streamlit 上线均需作者本人授权后执行；在这些操作实际成功前，不得表述为“已部署”或“已上线”。
