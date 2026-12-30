# telegram-task-router 0.2.2 运维手册

## 前提与边界

用于已配置 Telegram 的 `qa-dev`、`qa-test`、`qa-uat`、`qa-prod`，固定 Hermes v1.1.0（验证提交 `064c0c9df2d1df27a813b5978bcd11fd757dcb2d`）。宿主为 Multiplex，插件使用进程内加载，禁止另启轮询器或改主干。插件**不调整** Profile 的模型、工具、MCP、记忆、SOUL、技能、审批、Telegram 或流式配置。首次授权启用与卸载由管理员使用 Hermes 的插件管理 CLI 完成，插件本身不写配置。升级前确认用户有权使用原生 Telegram 工具；0.1 的 `toolsets` 不会成为 0.2 的权限上限。原生 Agent 的行为仍由 Profile 控制。

只有非流式、`require_mention` 开启、未启用自由响应和群观察的普通群文本使用并行路由。真实 topic 优先交还原生（不会用任务标识覆盖话题），私聊、附件、编辑、斜杠命令和按钮同理。路由插件不按用户过滤；成员授权、@、回复 Bot 和唤醒词由原生 Telegram 判断。群级授权可能允许整个群使用该 Profile 的工具，须在启用前确认。仅作者可接续已登记的任务，引用别人的提问不会继承其会话。授权群以外原有行为不变。Telegram 群隐私设置决定 Bot 能否收到对用户原消息的无 @ 回复。

## 准备

```bash
set -eu
umask 077
PROFILE=qa-test  # 每次仅选一个目标，核对后再换下一个
case "$PROFILE" in qa-dev|qa-test|qa-uat|qa-prod) ;; *) exit 1 ;; esac
QA="$HOME/.hermes/profiles/$PROFILE"; NAME=telegram-task-router
DEST="$QA/plugins/$NAME"; DATA="$QA/plugin-data/$NAME"
ZIP="$PWD/dist/telegram-task-router-0.2.2.zip"
qa() { hermes -p "$PROFILE" "$@"; }
qa gateway status; qa plugins list --plain --no-bundled
qa config get telegram.require_mention --json
(cd "$(dirname "$ZIP")" && shasum -a 256 -c "$(basename "$ZIP").sha256")
test -d "$QA" && test ! -L "$QA"
STAGE=$(mktemp -d "$QA/.ttr-upgrade.XXXXXX")
unzip -q "$ZIP" -d "$STAGE"
qa plugins validate "$STAGE/$NAME"
```

核对目标 Profile、Bot、上游版本、宿主 PID、其他 Profile 连接状态、包校验和与文件清单；`plugins validate` 会提示使用内部接口及仅支持进程内加载。核实该版本可用且已授权后再执行变更。以下步骤只用于指定命名 Profile，禁止共享宿主重启。

## 首装与独立配置

```bash
mkdir -p "$DATA" "$QA/plugins"
test ! -e "$DEST" && test ! -L "$DEST"
test ! -e "$DATA/router.json" && test ! -L "$DATA/router.json"
install -m 600 "$STAGE/$NAME/router.example.json" "$DATA/router.json"
```

只编辑 `plugin-data/telegram-task-router/router.json`，写入有效的 `bot_id`（正整数）、`chat_ids`（负整数群 ID 数组）、`max_parallel`（3–16，默认 3）。模板占位无效，未知字段拒绝启动，不回读旧插件设置。不得在此写密钥或任何 Agent 策略。不存在此文件或加载失败意味着原生 Telegram 仍可能自行接管，不能依靠它拦截未授权用户。

首次安装时，由管理员在排空工作后执行 `mv "$STAGE/$NAME" "$DEST"` 和 `qa plugins enable telegram-task-router --no-allow-tool-override`。不修改其他配置。重新加载只针对本次选定的 Profile；如未挂载，先核对宿主服务范围与空闲状态，再用官方命名 Profile 管理及重载接口，不能以 CLI 列表代替运行时验证。

## 从 0.2.0 / 0.2.1 升级

每个 Profile 独立安装，不复用其他 Bot 的 ID、配置文件或消息库。排空后按下节备份；另存原 `router.json`（权限 0600），只保留 `bot_id`、`chat_ids`、`max_parallel`。旧 `user_ids` 不能继续传入；先确认群授权范围，若需限制人员，请在 Hermes 原生授权层管理。代码和路由文件一起切换，回退也要一并恢复。不复制 `.env` 或 `state.db`。

## 从 0.1.x 迁移

1. 人工核对旧插件设置，将 **仅有** 的三个路由字段写入权限 0600 的独立 JSON；不得迁移 `toolsets`，不得恢复旧版的提示词中间件。确认用户已接受 Telegram 原生能力，不授予新的 Telegram 权限。无需为插件固定上下文长度。若曾经额外设置 Profile 参数，由管理员根据原值单独恢复，不将此操作写入安装或升级脚本。
2. 备份路由库、旧插件及旧插件命名空间，使用以下升级流程。在 v0.2 运行成功后仅清理 `plugins.entries.telegram-task-router.settings`；任何额外业务配置保留。不要覆盖整份 `config.yaml`。0.2 插件代码没有执行迁移配置的写入路径。
3. 旧 Task 只在作者首次追问时校验原始入站回执、旧 SID、创建来源和当前路由，使用 Gateway 的 `/handoff` 同源操作移动到独立 Telegram 会话。不是复制历史或重跑问题。首次迁移前确认旧会话已排空、没有其他人使用。缺失、跨会话、已移动或未确认时停止，不自动另开。旧库的 `policies` 表仅作历史保留，0.2 不使用。已迁移的会话不能用 0.1 的 CLI 路径安全续跑。

## 升级、回退、卸载

先暂停群内新请求，确认目标 Profile 无活动任务、审批、排队或以下未决记录。不要带着活动轮次热更新。

```bash
sqlite3 -readonly "$DATA/router.sqlite3" "SELECT state,count(*) FROM msg WHERE direction='in' AND state NOT IN ('done','denied','withheld','blocked') GROUP BY state;"
```

有输出时必须先逐条核实原生准入与是否在途。已核实终止的历史异常保留隔离记录；仍在途或归属不明则暂停升级。除上述显式迁移外只换代码，不覆盖独立配置、技能或数据库。

```bash
sqlite3 -readonly "$DATA/router.sqlite3" ".backup '$STAGE/before.sqlite3'"
sqlite3 -readonly "$STAGE/before.sqlite3" 'PRAGMA integrity_check; PRAGMA user_version;'
test -d "$DEST" && test ! -L "$DEST" && test -f "$DATA/router.json"
mv "$DEST" "$STAGE/previous"
mv "$STAGE/$NAME" "$DEST" || { mv "$STAGE/previous" "$DEST"; exit 1; }
```

预期 `ok` 与 `1`。只重载目标 Profile。对已服务的 v1.1.0 Multiplex，控制接口 `reload-plugins` 必须传完整 `home`，检查返回 home、`callbacks: telegram`、无待重连，再用对应实例的 `runtime.describe` 和 `plugins.list` 确认版本且没有加载错误。核对目标 Profile 日志 `Wired native handlers`，其他连接和宿主 PID 不变。

回退：若新版本尚未接入消息，在排空后移走新目录，恢复 `$STAGE/previous`，按旧版恢复插件自身设置并重载。已产生新会话或 handoff 时，不直接回退 CLI 版本，不用数据库快照覆盖新数据；优先停用、核对会话归属。卸载只在排空后执行 `qa plugins disable telegram-task-router`，确认回调已移除后再执行 `qa plugins remove telegram-task-router`。核对其他 Profile、配置及技能，保留 plugin-data 以供复查。不得删除 Hermes 会话。

## 验收与异常

在已有聊天历史的普通群内，先等第一个回答完成，再另发无引用的 @ 提问，确认两条准入记录的 `target_session_id` 不同，后者不带前者的历史。仅测空库同时发三条无法覆盖 Hermes 同群会话恢复。0.2.1 在首次提交及旧会话交接前预留独立原生会话，追问不重建。旧版发生过冲突时，保留原映射和历史，拒绝续用归属不明的会话；切勿去掉 `task.sid` 唯一约束或自动重放。若已有 `uncertain`，先逐条核对授权、原生准入终态及无在途任务；已终止且仅保留审计的历史记录不得在升级中直接改写为 `done`。发送前异常会尝试给出不含内部信息的提示，开始投递后的异常不再次发信。

```bash
sqlite3 -readonly "$DATA/router.sqlite3" 'PRAGMA integrity_check; SELECT direction,state,count(*) FROM msg GROUP BY direction,state; SELECT count(*),count(distinct sid) FROM task;'
```

新任务分三个代号，在同一群同时提问，再分别回复原提问与 Bot 回答。检查新会话来源为 `telegram`，三条独立且同任务有序，身份、工具、审批、输入状态与原生一致。再验证老任务、原生 Skill 话题和其他群。消息表只记录标识和状态，不保存正文；Gateway 自己保存会话。保留原生超时、窗口和会话轮换策略。未确认状态不自动重播；发生中断或无法确认归属时暂停该任务并人工核对，其他任务可独立运行。不要公开配置、真实消息、令牌或原始日志。
