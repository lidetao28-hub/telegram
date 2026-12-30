# telegram-task-router 0.2.2

Hermes v1.1.0 Multiplex Gateway 的 Telegram 普通群路由插件。支持 `qa-dev`、`qa-test`、`qa-uat`、`qa-prod` 分别安装，使用各自已连接的 Bot、路由设置和映射库；插件只处理消息归属、排队、会话分区和回执索引。不启动第二个轮询器，不修改 Hermes 源码。

## 用法

- 普通群内新发 `@你的Bot 问题`：每条创建独立 Task。默认最多三路同时提交，同一 Task 从入队到原生投递结束按顺序执行，实际并发还受 Gateway 和模型服务限制。
- 用 Telegram 的“回复”引用自己的已登记提问、追问或对应的 Bot 最终答复：可省略 @。未命中、跨用户、跨群引用不继承会话，只有通过当前 Profile 原生触发条件才会新开。引用文字本身不是身份依据。
- 只接管指定 Bot 和受管普通群的文本，不设人员白名单，由当前 Profile 的原生授权及消息规则决定是否响应。发送人 ID 用于区分任务归属，不作为准入名单。私聊、真实论坛话题（包括 General 和 Skill 话题）、附件及说明、编辑、命令、按钮和既有原生交互保留原生处理。升级时须从独立路由配置移除旧 `user_ids` 字段。
- `require_mention`、共享观察、自由响应、流式显示与话题配置均由宿主管理。需要非流式、要求 @ 的普通群；不支持的模式走原生，不为启用插件而改 Profile。

## 执行边界

使用官方 `register_platform_handler`。保留原生 `MessageEvent`、Telegram 身份及原生投递；不再创建本地 CLI 会话，不指定模型、提示词、工作目录、工具、记忆、审批或标题，不读取和改写 SOUL 或 Skill。Telegram 的模型、MCP、Skill、输入状态、格式、权限、限速及超时由 Hermes 决定。会话历史按任务分开，Profile 共享记忆、文件和外部系统不是任务沙箱。旧版 `toolsets: []` 不再限制原生 Telegram 权限。

- `__init__.py` / `resolver.py`：只读独立路由配置、PTB 首匹配、消息引用解析。
- `store.py` / `lanes.py` / `router.py`：SQLite 去重及映射、FIFO、跨任务并发、结果未知时暂停该任务。
- `compat_v110.py`：仅在 1.1.0 的普通群使用 `prospective_thread_id` 区分会话键，不更改真实 `thread_id`、用户、群或 Profile。以宿主的 Telegram handler 执行；旧版会话通过 Hermes 原生 handoff 按需接续。
- `delivery.py`：在单轮交付时旁路记录原生回执，绝不替换共享适配器。没有最终回执的临时提示、进度及重放消息不能保证作为追问锚点。

该版本依赖进程内适配接口。升级 Hermes 前必须重跑隔离验证；群级命令不按任务重定向，不能假定 `/stop` 会停止某一条任务。

新任务会在原生消息分发前预留空会话并校验归属，避免同一群成员的历史会话被误恢复。检测到旧版多条路由共用会话时，拒绝续用；请不引用旧消息重新 @ 提问。

## 安装

[运维手册](docs/operations.md) · 模板 `router.example.json`（仓库中位于 `telegram_task_router/`）。发布物 `dist/telegram-task-router-0.2.2.zip` 及同名 `.sha256`。仓库另有 [开发说明](docs/development.md) 和 [验收记录](docs/acceptance.md)。
