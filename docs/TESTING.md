# 测试与验收

仓库的 [GitHub Actions 工作流](../.github/workflows/ci.yml) 在推送和发起合并请求时运行前后端回归。后端使用 Python 3.12 和临时 PostgreSQL 17 测试库，执行 Alembic 迁移并载入演示数据。前端使用 Node.js 22 内置测试运行器。当前提交的结果见 [GitHub Actions](https://github.com/Taylor-Chan-ICS/zhixu-study-assistant/actions)。

2026 年 12 月 13 日基于主分支提交 **0e99604** 的整理分支完成本地回归，后端 485 项、前端 115 项全部通过。独立空库升级至 **029_assessment_topics** 后实际包含 28 张业务表。

## 覆盖范围

| 模块 | 主要检查 |
| --- | --- |
| 账户与课程 | 自主注册、默认课程、账号及课程隔离 |
| 问答与学习记忆 | 流式答疑、并发排队、课程范围、组合检索与原消息定位 |
| 课程资料与知识整理 | 资料上传、分类、Office 预览、教材分章整理和原页链接 |
| 题库与练习 | 导入、题型约束、标注、批改、草稿、得分查询和导出 |
| 数据库 | 初始化与迁移、主外键、唯一约束、触发器及数据保留 |
| 移动端 | PWA 资源、安装提示、版本更新和移动端布局 |

## 本地运行

先安装 Python 3.12 和 PostgreSQL 17，创建一个名称以 `_test` 结尾的专用库。Windows 在仓库根目录运行：

```powershell
powershell -NoProfile -File scripts/setup.ps1
powershell -NoProfile -File scripts/test.ps1 -DatabaseUrl 'postgresql+psycopg2://127.0.0.1:5432/study_assistant_test'
node --test tests/test_frontend.js tests/test_registration_frontend.js
```

上例连接地址按本机 PostgreSQL 用户及认证方式填写。测试脚本迁移专用库、载入演示数据并执行回归，生成的数据文件和 JUnit 结果写入 `.runtime`。

macOS/Linux 在已安装锁定依赖的虚拟环境中，可按[工作流](../.github/workflows/ci.yml)执行 `alembic upgrade head` 和独立目录的 `seed` 初始化。将 `DATABASE_URL` 与 `TEST_DATABASE_URL` 设置为同一测试库，再运行 `python -m pytest -q tests` 和上面的 Node.js 命令。示例问答的日期以初始化时的上一自然周为准。

## 运行验收

- 浏览器依次检查登录、课程切换、问答与引用、学习记忆组合检索、资料预览、知识整理、题库和成长中心。需要测试实际文件转换时，按 [Office 预览说明](OFFICE_PREVIEW.md)配置 LibreOffice。
- 用两台设备登录同一测试账号，检查问答和作答同步。移动端的系统安装、独立窗口及离线入口见 [PWA 指南](MOBILE-PWA.md)。
- 自动回归使用离线模式和受控 HTTP 响应。真实模型的在线连通性见 [AI 接入](AI-INTEGRATION.md)，24 道问答的教材核验见 [人工评测方案](AI_EVALUATION.md)。

## 历史验收批次

| 日期 | 当时的范围及结果 |
| --- | --- |
| 2026-11-13 | 课程空间首版，71 项后端自动测试通过 |
| 2026-11-18 | 新版界面与 AI 接入基线，107 项后端、18 项前端测试通过 |
| 2026-11-18 | 加入自主注册，114 项后端、24 项前端测试通过 |
| 2026-11-19 | 回答偏好和在线模型选择，161 项后端、38 项前端测试通过 |
| 2026-11-22 | 迁移 009、题型约束和历史检索，304 项后端、77 项前端测试通过 |

各批次独立运行。[原测试记录](https://github.com/Taylor-Chan-ICS/zhixu-study-assistant/blob/0e99604/docs/TESTING.md)保留验收背景与测试范围。
