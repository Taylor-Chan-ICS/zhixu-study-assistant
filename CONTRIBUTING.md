# 一起开发「知无不言」

每人克隆同一个 GitHub 仓库，在自己的电脑运行项目。代码通过分支和 Pull Request 合并；每个人的数据库、账号、聊天、上传文件和 API 密钥留在自己的电脑。

## 第一次参与

1. 接受仓库邀请，安装 Git（含 Git LFS）和 Python 3.12。开发运行使用 PostgreSQL 17。Node.js 22 仅用于前端测试。
2. 在 GitHub 仓库点击 **Code** 复制地址，然后克隆：

```sh
git lfs install
git clone https://github.com/Taylor-Chan-ICS/zhixu-study-assistant.git
cd zhixu-study-assistant
git lfs pull
```

3. 按 README 创建 Python 虚拟环境和自己的 PostgreSQL 数据库，再进行迁移。`.env.example` 可以复制为 `.env` 后在本机填写；不要提交 `.env`，也不要把同学的学习库当作自己的测试库。
4. Windows x64 同学可以直接双击 **`双击启动_同学版.cmd`**，使用仓库内的便携 PostgreSQL 和离线依赖。[同学运行说明](先看这里_同学运行说明.md)

## 日常修改

先更新主分支，再为这次修改建一个名字清楚的分支。例如修改推荐页面：

```sh
git switch main
git pull --ff-only
git switch -c feature/practice-recommendation
```

修改后先查看差异，确认没有密钥、真实账号数据、数据库备份、虚拟环境或运行缓存：

```sh
git status
git diff
git add <本次修改的文件>
git commit -m "完善推荐练习页面"
git push -u origin feature/practice-recommendation
```

回到 GitHub 点击 **Compare & pull request**，写清楚改了什么、如何验证。由另一位同学查看差异并合并。合并后再回到 `main` 拉取；尽量不要多人直接修改并推送 `main`，也不要用强制推送覆盖同学的提交。

## 验证修改

后端测试必须使用**名称以 `_test` 结尾的专用空数据库**。不要把日常学习数据库传给测试脚本。Windows 示例：

```powershell
powershell -File scripts/setup.ps1
powershell -File scripts/test.ps1 -DatabaseUrl 'postgresql+psycopg2://postgres:你的本机密码@127.0.0.1:5432/study_assistant_test'
```

脚本会校验库名，使用离线模式、关闭后台工作线程，执行迁移和演示初始化，再运行 pytest。测试用的示例导出写到 `.runtime/test-seed`。

前端测试：

```sh
node --test tests/test_frontend.js tests/test_registration_frontend.js
```

GitHub 的 **Checks** 会在推送和 Pull Request 时自动运行后端及前端测试。CI 使用临时 PostgreSQL 和离线示例，不使用任何人的 API 密钥，不执行付费模型调用。测试通过说明现有回归检查通过；涉及界面、图形、推荐或出题的改动，仍要在浏览器核对实际效果。

## 文件放在哪里

| 目录 | 内容 |
|---|---|
| `web/` | 页面、交互 JavaScript 和样式 |
| `app/` | FastAPI 接口、模型接入、资料处理、陈氏图、推荐服务 |
| `migrations/`、`sql/` | 数据库迁移及课程展示 SQL |
| `tests/` | 后端和前端回归测试 |
| `docs/` | 接口、数据库、功能及使用说明 |
| `data/` | 预置文字、资料元数据和明确标记的演示样例 |
| `data/course_attachments/` | 以原文件名保存的课件与扫描教材 |
| `vendor/` | 便携版 PostgreSQL 及 Windows 离线依赖 |
| `materials/待导入题库/` | 可导入的核验题库文件 |

数据库结构变化应添加新的迁移，不要修改已经共同使用的旧迁移。讨论问题时尽量附上复现步骤和错误信息；截图或日志先检查是否带有个人信息、密码或密钥。
