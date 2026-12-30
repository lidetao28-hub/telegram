# telegram-task-router 验收记录

## 0.2.2 · 2026-12-28 · 四个 Profile 的原生群授权

- 取消插件人员名单。独立配置只含 `bot_id`、`chat_ids`、`max_parallel`。发送人 ID 用于绑定任务和校验引用归属，不作为准入名单。各 Profile 保留 `require_mention` 和原生群授权、静音、审批规则。
- 隔离全套 `61 passed in 162.23s`，Ruff 检查和格式通过。使用四个命名 Profile 分别测试同一 ZIP、临时 Multiplex 和回环 Bot/模型；每个无工具用例均覆盖两位群成员分别新建任务和继续本人任务，验证不同 Task、历史隔离和正确的回复锚点。另验证原生准入拒绝、执行前撤权以及跨 Profile 拒绝接管。
- 实际安装 qa-test、qa-uat、qa-prod，升级 qa-dev。四个运行时均返回 `0.2.2`、已启用且无加载错误，各自日志确认 Telegram 回调挂载；四个 Bot、四份独立映射库，连接正常，Multiplex PID 未变。qa-dev 升级前的 18 个任务和 56 条消息映射保留，历史未确认状态不重放。首装只授权启用插件，禁止工具覆盖；核对的 Telegram 配置与审批值未变，SOUL 和技能文件元数据无变化。
- 上述现场检查不等于四个 Bot 的实群收发验证。未向真实群投递测试问题。建议两名群成员分别 @ 各 Bot 并引用各自消息复测。
- 包：`dist/telegram-task-router-0.2.2.zip`，SHA-256 `6d2d3b3afcbd2105b8409b310bb40c7966d18d7807dc1dc0e16a91a6f8d95f09`。

## 0.2.1 · 2026-12-28 · 同群多任务误恢复及无回复

- 线上 0.2.0：同一群、同一用户的多条新问题有不同的路由键，但 Gateway 复用了同一个历史 SID。四条未投递消息中三条原生回执为完成，一条为取消。插件绑定阶段触发 `task.sid` 唯一约束，未发出答案。没有移除约束、删除旧会话或重放原请求。
- 原因：Hermes 1.1.0 在精确键未命中时按真实 peer 恢复，条件没有 `prospective_thread_id`。先前的空库三路并发不足以发现已有会话的回退问题。隔离回归在修复前证明后发问题读到了早先任务的历史。
- 修复：普通群新任务先使用宿主 `force_new=True` 预留独立的空会话，校验键、来源及归属，先持久化 SID 再调用 Telegram 原生处理器。旧版 handoff 也先预留空目标。已绑定会话如有其他路由也指向同一 SID 则拒绝续用。投递前异常尝试发送脱敏提示，不重放；投递已开始则记录 `delivery_unknown`，不重复发信。
- 隔离验证 `42 passed in 74.25s`，含有历史时顺序新建、重启、旧任务迁移、迁移后原任务继续、并发、重复路由拒绝和异常提示。Ruff、格式、ZIP 校验与 Hermes 插件校验通过。仅热加载 qa-dev，运行时 0.2.1、回调已挂载；升级前 13 个任务与 30 条消息索引保留。用户实群复测另计。
- 包：`dist/telegram-task-router-0.2.1.zip`，SHA-256 `9f6ddec71801ceae6666b769cc7028f1117a73396e998dd5b9fb6947e352b384`。

## 0.2.0 · 2026-12-28 · 原生 Telegram 路由

- 隔离验证：固定 Hermes v1.1.0 `064c0c9df2d1df27a813b5978bcd11fd757dcb2d`，`38 passed in 88.09s`。Ruff、格式、`git diff --check` 和 `plugins validate` 通过。校验器提示进程内适配和私有接口依赖。独立复核超时中止，不记为通过。
- 普通群：真实临时 Multiplex + PTB，回环 Bot API 和模型服务。三条首轮输入在模型端同时进入屏障；新会话 `source=created_source=telegram`。执行中追问、冷启动后引用 Bot 回复、用户隔离、原生输入状态和回复锚点通过。Gateway 自行决定工具与工作目录；带工具的测试包含本机受控 terminal 与测试 MCP。
- Skill 对照：插件启用与卸载后，两个真实话题都由原生处理一次，准入记录保留同一个 `auto_skill`，模型、工具清单及身份一致。两边均未在会话消息中观察到测试 Skill 正文，不能由此声称指定 Skill 强制执行。测试 Profile 的配置、SOUL、测试技能文件和独立路由设置内容一致。
- 旧任务：隔离实例创建真实 0.1.x 来源的会话，重启后原生 handoff 保留历史和 SID，来源由 `tool` 变为 `telegram`。拒绝已有其他输入或会话头已改变的旧记录；没有用线上会话重放测试。
- 包：`dist/telegram-task-router-0.2.0.zip`，SHA-256 `2ae8368d49fddbeb2a778b90d6b12ab26e9e66174dabace8be05df0bf54b538d`。生产变更及实群结果与上述隔离结论分开记录。下文仅为 0.1.x 历史记录。

### qa-dev 切换核验（2026-12-28）

经用户确认使用原生 Telegram 权限后，只对 qa-dev 热加载。实际运行时版本 `0.2.0`，Telegram 回调已挂载，未重启平台或 Multiplex 宿主，其他 Telegram 连接状态保持不变。原 8 个 Task、24 条消息映射完整；没有重放历史问题。旧任务由作者首次追问时按需接续，不代表所有旧任务已实际执行 handoff。

只迁移原 Bot、群、用户和并发数至权限 0600 的 `plugin-data/telegram-task-router/router.json`。通过 Hermes CLI 移除旧 `.settings` 与上次部署的 `model.context_length` 固定值，保留插件启用声明和 `allow_tool_override: false`。比对所查配置项、SOUL 与技能文件元数据，未发现其他变化。没有向真实群发测试消息，真实群新问题、旧任务追问及知识库使用效果待确认。

## 0.1.3 · 2026-12-26 · 响应速度、输入状态与 Profile 身份

- 0.1.2 无 @ 追问已经用户实测通过。新问题样本中，4 次冷启动从接收至 agent_ready 为 3135–3446 ms。问名字时的旧提示词是默认身份；主模型结束后另有约 4.5 秒的自动标题等待。
- 修复前：回环 Bot API 没有 `sendChatAction`，事件等待超过 250 ms；启用自动标题后，每个新 Session 都触发额外标题请求。修复后 `40 passed in 61.69s`，Ruff 检查与格式、ZIP 校验、Hermes `plugins validate` 均通过。仍依赖 1.1.0 内部接口和进程内运行。
- A/B：分别解压两个 ZIP 到隔离的临时 Profile。相同 Hermes、固定测试窗口、自动标题开启、回环模型和 Bot API，依次送入 6 个独立问题，计算从测试队列入站到 Bot API 收到 `sendMessage` 的耗时。去掉每版首轮，余下 5 次的中位数由 502.2 ms 降至 170.9 ms；两批各 6 条，模型 HTTP 请求总数由 12 降至 6。仅代表本地回环，不是线上端到端耗时承诺。
- 测试覆盖普通群、话题、General、限速与失效、撤权、卸载清理、完成事件错配、漏事件和断连。临时 Gateway 冷重启前后的模型请求均只带目标 SOUL，未带共享记忆。用升级前身份问题的旧提示词和临时映射副本离线验证已安装中间件：身份及 Telegram 规则进入系统消息，用户正文及原记录不变，未向真实群重发。
- qa-dev 热重载确认 0.1.3、回调已挂载、其他 Profile 保持连接。8 个任务、24 条原映射均保留。仅在 qa-dev 将 `model.context_length` 由未设置固定为既有路由日志反复采用的 1050000；不是对供应商最大容量的独立验证。回滚命令见运维手册。待真实群复测可见状态、身份和时延。
- 发布包 `dist/telegram-task-router-0.1.3.zip`，SHA-256 `42b81e401a14092d98b2ff481422a53cbf83ce86b5b791174337bcde907c3faf`。

## 0.1.2 · 2026-12-26 · 已知任务无 @ 追问

- 现场：首轮问题和答复都已入库，后续无 @ 追问没有入库。旧版本的显式提及检查会丢弃回复 Bot 的消息，而回复原提问还会被 Hermes 原生提及门槛拒绝。按两种操作各自复现，旧版均为 0 次入队。
- 修复：不修改全局 `require_mention`。只对同 Bot、群、话题、发送人且已有父消息映射的追问允许省略 @。持久化时再次检查父消息归属，不允许失配后退回到新建。普通未 @ 消息、未知引用、仅提及其他对象和跨人引用不入队。
- 隔离测试：`33 passed in 69.94s`；Ruff、ZIP 与 Hermes 插件校验通过。普通群及话题群的真实 PTB + 回环 Bot API/模型测试覆盖执行中无 @ 回复原提问、重启后无 @ 回复 Bot、带 @ 的追问、拒绝未授权用户和未知引用。
- qa-dev：限定 Profile 热加载后，运行中 `plugins.list` 返回 0.1.2、已启用、无加载错误，日志确认回调挂载。对升级前的映射库做备份和只读比对，全部原记录保留。用合成的无 @ 回复调用已安装的解析器和只读查询，三条既有问题与三条对应 Bot 回复的映射全部匹配原任务。未向真实群发消息或重放历史输入，修复后的实际群内追问待用户复测。
- 包：`dist/telegram-task-router-0.1.2.zip`，SHA-256 `58f65ed910f474fee6022350e3e7560226a66eb65e7104e2b4e8f85e52030e87`。

## 0.1.1 · 2026-12-26 · 无自动批准版本

- 移除 `prompt.submit` 的 `unattended` 参数。`tests/test_runtime.py::test_receipt` 最初在旧包提交参数下触发 `_yolo_active() == True`；修订后将实际提交参数交给 Hermes `admit_finite` 和 `finite_turn_scope`，确认未开启 YOLO 且需批准的代码执行请求被 `check_execute_code_guard` 拒绝（未执行该操作）。
- 全量插件测试 `30 passed in 79.13s`，Ruff 检查和格式校验通过。`tests/test_wire.py` 分别验证空工具集、隔离终端与测试 MCP 两种配置；前者模拟只有群授权和指定个人白名单的配置，模型收到的工具清单为空，冷重启后仍为空。临时映射库只读核对为 3 个独立会话、5 次入站完成、5 次出站确认、3 项空工具策略。
- Hermes v1.1.0 `plugins validate` 通过，仍有私有 API、仅支持进程内加载提示。包 `dist/telegram-task-router-0.1.1.zip`，SHA-256 `e908a5d916cb462c18a36f4a536605d9b2e541fd7b0698b10d3b27a487385a33`，校验通过。真实群内问答需由白名单用户验证，不能用回环测试替代。

## 0.1.0 历史验收记录

2026-12-26 · macOS · 源码版本 `2436fd4` · Hermes `v1.1.0` (`064c0c9df2d1df27a813b5978bcd11fd757dcb2d`) · Python 3.14.9 · PTB 22.8 · websockets 15.0.1 · MCP SDK 2.3.0。

**结论：本地隔离验证通过；未部署生产，不等于真实 Telegram 群验收。** 测试在临时副本和独立 HOME 中运行，没有使用生产 Bot Token 或生产模型密钥。生产宿主及 qa-dev 配置未操作。复现见 [开发说明](development.md)。

## 实际运行结果

- 插件回归：`pt tests` → `29 passed in 69.36s`；上游选定契约（含参数化用例）→ `7 passed in 5.94s`。包括空路由拒绝、origin 需要人工入站、插件 handler 顺序、合法本地会话拥有者的 unattended 授权及热重载去重。
- `ruff check` 通过；`ruff format --check` 报告 17 个文件已格式化。`git diff --check` 通过。
- ZIP 白名单、解压重载、完整性测试、二次构建逐字节比较、SHA-256 回读均通过。对解压目录执行 `hermes plugins validate` 返回 `Validation passed.`；另有私有接口及 in-process only 提示，**不是官方插件目录兼容认证**。
- 包：`dist/telegram-task-router-0.1.0.zip`；SHA-256：`f7d5e142c3d247b17e571edbadb642baaab252f64a841728d5f2a64d43905eea`。

## 对照七项要求

| 标准 | 本地证据 | 生产仍需验证 |
|---|---|---|
| 1. 三路并行 | `tests/test_mux.py` 在相同 Multiplex 下创建三个不同逻辑 Session，回环模型三个请求会合后才返回；`tests/test_wire.py` 同一 Bot、用户、群和话题，三条独立问题同时进入模型，并通过第二道屏障证明三个实际终端工具进程同时在运行。 | 实际供应商的并发额度、响应延迟。 |
| 2. 不打断与 FIFO | A1 后马上送 A2，再送 B、C。前三个到达模型的请求为 A1/B/C，A2 后到；`test_fifo` 还有 A3 及第四条任务。 | 真实长任务与限流下的体验。 |
| 3. 引用续聊 | 提问、追问、Bot 多段答复均已覆盖；未 @ 回复、其他用户、跨域与未知引用有单独测试。 | 目标群的权限、隐私模式、真实消息类型。 |
| 4. 上下文隔离 | 检查模型接收的消息、独立工作目录、人工注入的共享 MEMORY 测试标记不入请求。使用本地 stdio MCP `ttr_ping`，回复中读回 `MCP_PROOF_OK`。 | 现有 qa-dev 插件、技能、MCP 与外部账号的资源边界；不承诺终端是系统沙箱。 |
| 5. 回复锚点 | PTB 22.8 接到本机模拟 Bot API 的 getUpdates，真实打包插件经 Gateway 执行，用 sendMessage 返回触发消息 ID 和真实话题。补测长消息、General、限流、撤权、网络异常。 | Telegram 真实网络和客户端显示。 |
| 6. 重启恢复 | 临时 Gateway 退出，替换相同版本 ZIP 并用相同数据目录启动另一个实例，检查 instance_id 改变、历史只含 A 且 Session 未变。失败不自动重投，未知轮次阻断该任务，不影响其他任务。 | 生产命名 Profile 重连；不承诺未完成轮次的自动重放。 |
| 7. 独立部署 | 临时 qa-dev 上用 CLI 配置、启用、禁用、同版本换包、回退、移除；分进程读取注册工厂计数 1→0→1→1→0，移除后映射库保留，临时 sibling 无插件数据。全链路中宿主与 sibling 均未生成本插件数据。 | 实际不同版本迁移和生产其他 Bot 的无中断验证。本次并未测试不存在的新 schema。 |

### 最后一次回环测试的 SQLite 只读核对

`PRAGMA integrity_check` 为 `ok`，实际 3 个 Task、3 个不同 Session、5 条入站 `done`、5 条出站 `sent`。下列是**临时测试 ID**，后续运行的出站顺序可能不同：

| 本轮问题 | 引用 | Bot 回包 | 任务 |
|---:|---:|---:|---|
| 11 | 无 | 501 | A |
| 12 | 11 | 503 | A |
| 13 | 无 | 502 | B |
| 14 | 无 | 500 | C |
| 22 | 501（进程重启前 Bot 回复） | 504 | A |

## 待授权灰度

只在明确指定的 qa-dev Bot、测试群和可信用户范围内，按 [操作手册](operations.md) 和 [原计划 §6](implementation-plan.md) 验证。先确认是否启用终端及哪些具体 MCP/工具，核对 YOLO、`ignore_rules`、真实按话题技能约束；记录每轮实际锚点、去标识的 Task/Session、一条恢复证据和其他 Profile 连通性。未批准前不启停生产 Profile、不发 Telegram 消息。
