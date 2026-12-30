# telegram-task-router：Hermes v1.1.0 实施与验收计划

> 项目实施版 · 以本节修订和 `docs/acceptance.md` 的实测证据为准，后面的原始任务和代码块保留作设计、TDD 和评审依据，不应把样例逐段覆盖到已经实现的源码。生产操作不是本次开发授权范围。

## 0.2.2 多 Profile 修订

支持 qa-dev、qa-test、qa-uat、qa-prod 按 Profile 分开部署。插件只接受 Bot、群和并发上限，不维护 Telegram 人员白名单。谁能触发由该 Profile 的原生 Telegram 规则决定，actor 只参与消息和任务归属核对。下文历史版本的单一 Profile、人员白名单和配置示例不再适用。

## 0.2.0 纯路由修订（优先于所有 0.1 历史快照）

使用平台原生 Telegram 消息入口、审批、工具、身份与投递。只为普通文本群分配会话键；真实话题和 Skill 绑定交回原生，不再调用本地会话 RPC、覆写提示词或设置工具。配置迁移到独立的 `plugin-data/telegram-task-router/router.json`，只含路由字段。0.1 命令与样例均为历史记录，不能用于当前安装。以 [运维手册](operations.md) 和 [开发说明](development.md) 为准。

## 0.1.2 追问修订（覆盖历史快照的严格 @ 规则）

新问题仍需显式 @。当 Telegram 原生回复指向同一用户在相同 Bot、聊天、真实话题内的已知入站提问或出站答复时，可不带 @ 继续。未命中或只 @ 其他对象时保持静默。入站预查映射，写入时再核对 Task；权限、原生控制、并发上限、工具和审批策略均保持不变。`tests/test_wire.py` 覆盖执行中回复提问与重启后回复 Bot 的无 @ 场景。

## 0.1.1 灰度修订（优先于下方历史快照）

Telegram 路由只提交普通 `finite=True` 轮次，删除 `unattended=True`；不请求自动批准。首次启用范围为 qa-dev 下一个现有授权群和一位指定用户，工具集为空。真实 ID 仅写入 Profile 配置，不写入项目。原计划中的 YOLO、Git 提交步骤不适用于本次部署。执行和复现请参阅 [当前手册](operations.md) 和 [开发说明](development.md)。

## 评审后的执行顺序

1. 固定 Hermes v1.1.0，临时 HOME、临时副本、回环模型和模拟 Telegram 传输。验证上游拒绝空路由、PTB 首匹配、同一真实来源的 key 碰撞。
2. 在同一临时 Multiplex 的 qa-dev 上创建三个真实 Session，验证相同拥有者的请求、终态、重启恢复。只允许路由轮次使用 YOLO；不写全局审批配置。把工具集与审批模式分开验证，先不带工具，再验证真实工具并发，不自动继承整个 CLI 工具集。
3. 通过后再做映射、队列、锚点、异常和插件打包。验证入口不能吞掉原生控制交互、未知结果不能盲重投、模型请求不能混入其他任务历史。
4. 离线验证不代替 qa-dev 现有工具/MCP、真实 Bot、真实供应商、升级回退验收。所有未完成项写入验收记录，不直接改动任何运行中的 Profile。

## 代码落地差异与查阅顺序

- 执行命令以 [开发说明](development.md) 为准：隔离环境仅构建所需 extras；上游 fixture 接管临时 Home，插件 pytest 显式加载 asyncio。原始样例不是一键执行脚本。
- 实现改用 `source="tool"`（本地第三方集成标签），`ignore_rules=True`，恢复时 `omit_messages=True` 避免把整个历史读回插件。Gateway 仍提供会话历史给模型。默认无工具，也允许名称受限、与 Telegram 策略一致的工具集。`policies` 表拒绝跨工具清单复用会话。
- `tests/test_wire.py` 覆盖从本地 Bot API 到真实 Gateway、三路终端、stdio MCP、反向回复映射和进程重启；替代原 4.8 中直接构造 Question 的集成方式。另保留无工具三方屏障测试。运行数据和未验收项目看 [验收记录](acceptance.md)。
- `blocked` 隔离有未确认历史的任务，不自动重放。`native_control` 在 PTB 首匹配之前保留原生交互。具体配置及运维操作使用 [当前手册](operations.md)，勿使用下方历史快照覆盖新版模板。

## 执行记录

- [x] §0–1：隔离副本、上游契约、相同来源 key 碰撞复核、Gateway 三路推理与进程重启。
- [x] §2–3：消息解析与映射、FIFO、受限并发、逐段回包、失败隔离与撤权。
- [x] §4：PTB 入口与真实 Multiplex 回环链路、并发终端及隔离测试 MCP、历史恢复。
- [x] §5：项目文档、可重复 ZIP、临时环境同版本替换与卸载演练。
- [ ] §6：生产灰度待独立授权。后文快照中的原始勾选项不作为状态来源，详见 [验收表](acceptance.md)。

## 初始计划快照

> 本文是未来实施说明，不是已实现的插件或测试报告。只有取得实施授权后才执行下面的命令。生产部署、真实 Telegram 发信、重启 qa-dev 另行授权；绝不重启生产宿主来做实验。

## 目标

在现有 Multiplex Gateway 的 `qa-dev` Telegram Bot 上，让同一聊天、同一真实话题中的三个新 @ 问题同时执行，引用任一历史提问或机器人答复时按原任务顺序继续，结果逐条回复到本轮提问，重启后仍能恢复。

## 现场与依据

- 工作区 `/Users/detaoli/works/todder/telegram-bot-task-router`，`main`，初始仅 GitLab 模板 `README.md`，没有插件、测试框架和构建脚本。不要改远端、主干安装目录或别的 Profile。
- 只读检查：`~/.hermes/hermes-agent` 对应 `v1.1.0`，HEAD 和 `~/.hermes/gateway_state.json` 的 `code_sha` 都是 `064c0c9df2d1df27a813b5978bcd11fd757dcb2d`，状态文件记录 `running`、`qa-dev:telegram=connected`。`qa-dev/config.yaml` 中 `telegram.require_mention: true`、`observe_unmentioned_group_messages: false`，有聊天白名单和 MCP 配置。未读取 Bot Token，未访问外网，未实测会话或并发。
- 依据为该版本随附官方文档和源码，以下路径均相对于上述 Hermes checkout，**仅查阅**。上线前复核官方文档 https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/ 、https://hermes-agent.nousresearch.com/docs/developer-guide/gateway-local-sessions 和 https://hermes-agent.nousresearch.com/docs/user-guide/multi-profile-gateways ，不把新版文档当成本版契约。

| 已查路径 | 对方案的影响 |
|---|---|
| `apps/docs/content/en/user-guide/features/plugins.md:1246-1265`、`gateway/run_plugin_injection.py:311-344,421-449` | `ctx.inject_message(session_key=...)` 查现有路由；`origin` 按真实聊天路由合流，启用 SessionAuthority 时还要该聊天已有人类入站凭据。True 仅代表接受调度。不能拿 UUID 冒充 session_key，也不需给插件开 `allow_gateway_injection`。|
| `gateway/session.py:752-798`、`gateway/session_detached.py:1-23`、`gateway/platforms/base.py:3756-3795` | 同人同群同话题不同 message_id 默认同 key；`gateway_session_key` 是一致性检查，不是改写；detached 路由不回原聊天。不同聊天、真实 topic、显式 `/bg` 均不能替代同 topic 自动拆任务。`queue` 只串行，`steer`/interrupt 仍操作旧会话。|
| `apps/docs/content/en/developer-guide/plugins/index.md:2853-2899,2985-3013`、`plugins/platforms/telegram/adapter.py:2715-2735,2972-2978,5829-5833,5881-5895` | `ctx.register_platform_handler` 可在 PTB group 0 同组首匹配、早于原生文本合并；group 99 是观察者。原生 require_mention 也允许直接回复 Bot，不能把它当严格显式 @。不能再开 polling/webhook，也不能仅依赖晚于批处理的生命周期钩子。|
| `apps/docs/content/en/developer-guide/gateway-local-sessions.md:15-27,158-202`、`hermes_cli/gateway_runtime_attach.py:92-116`、`hermes_cli/gateway_chat_view.py:392-415,589-597` | 使用现有宿主的 Profile 限定连接，按 `request_id` 建持久本地会话，`stored_session_id` 是逻辑会话 ID；`prompt.submit` 的 `admission_id` 与终态结果关联。不是 Telegram 原生会话。|
| `gateway/run_adapters.py:1498-1519,1673-1694`、`gateway/run_inbound.py:158-264`、`gateway/session_identity.py:46-64` | 本地 RPC 不自动具备 Telegram 授权语义。必须复用来源身份、入站 hook、授权、暂停和静音检查；不允许把普通 Telegram 用户提升为本地操作员。|

## 架构（选型与边界）

插件通过公开的 `ctx.register_platform_handler('telegram', factory)` 在原 PTB Application 内限定 Bot、聊天和普通消息，在原生批处理前完成显式 @、鉴权和入站建档，随后立即返回；其余聊天、Profile、命令和按钮留给原适配器。SQLite 保存消息→Task→真实逻辑 Session 的关系，按 Task 排 FIFO，跨 Task 用有界并发，当前轮的每个回复片段均保存 Telegram 回执。`compat_v110.py` 隔离所有 Hermes 私有调用，复用已有 Multiplex 的本地会话 RPC 而不替换 Telegram 平台；如果真实并发、授权或会话恢复验证失败则停止发布，不改源码、不伪造 thread、不降级到共享会话。

### 先定规则，避免实现者猜测

| 场景 | 唯一行为 |
|---|---|
| 白名单内人工发送 `@本Bot 问题`，无父消息 | 新 UUID Task，`session.create` 只在执行轮首次启动时调用；相同文本不同消息 ID 是不同任务。|
| 显式 @ + Telegram 原生 reply / 局部引用，有同域父 ID | 已映射入站、Bot 首段/中段/末段均找回同 Task；本轮还在排队也可被引用。只用 `reply_to_message.message_id`，不按文本、最近任务、`quote.text` 或 `message_thread_id` 猜。|
| 没 @，包括直接回复 Bot、仅引用里有 @、@ 别的 Bot | 目标聊天内不建档、不调模型、不发消息。与“引用 Bot 回复”冲突时以明确的“未 @ 忽略”为准。|
| 无父 ID、外部引用、父消息不在同一聊天/话题/发信人、查无映射 | 新任务。群内默认不允许他人借引用读历史；已知 Task 的 Session 被删除或不匹配则提示无法恢复，不能悄悄新建或回落。|
| A1→A2→A3，A2 引用 A1，A3 引用 A2 | 顺序完成并投递；A2 的结果回复 A2，不是 A1；根 ID 仅作审计。A 卡住不能占用三个并发名额。|
| 文本或带说明的媒体 | 首版路由文本、caption 中的问题；不下载二进制，不把附件声明为已读。媒体内容理解、原生流式编辑、原生任务级 `/stop` 不是本版能力。若业务依赖这些或 qa-dev 的工具、技能/按 topic 提示策略，须在上线前确认，不能宣称本地会话与 Telegram 功能等价。|
| 其他输入 | 原生 `/命令`、按钮、非目标聊天、非目标 Bot 不捕获；目标聊天内非命令无文本/无说明的普通消息忽略；编辑不重跑，频道、匿名发言、Bot 发言不创建任务。原生验证码先交原处理器，绝不进模型。|

隔离范围是历史、会话、执行、队列、回复。相同 Profile 的模型、系统提示及已有长期记忆不是安全沙箱。首轮验证显式 `toolsets=[]`、独立空 cwd，**仅限经批准的可信 qa-dev 成员**。允许路由任务使用 YOLO（本版 `prompt.submit` 的 `finite=True, unattended=True`），不再把自动批准本身列为阻断项。此授权仅针对路由任务，不修改任何 Profile 的全局审批模式，不扩大工具集或发送人范围，不绕过 Hermes 强制拒绝规则。检查是否有跨会话读写的记忆插件、自动提取、hooks、规则及额外工具；无法隔离动态记忆或保持其余授权边界时停止上线。

## 实施约定

- 下列时长为每个勾选项的主动工作 2–5 分钟，下载、构建、等待测试另计。所有插件包源文件在仓库 `telegram_task_router/`，安装目录和 manifest ID 为 `telegram-task-router`，用相对导入；不要导入名带连字符的绝对包。
- 每个代码项只做一轮：创建所列测试（同名文件已有内容则追加），按给出的 `red` 运行并确认指定断言因缺功能失败；再粘入对应最小实现，执行 `green`。新的 API 用测试内 `getattr(..., None)`/`hasattr` 或文件存在性断言，不能用收集异常、错误环境或超时充当 RED。若已绿，记作契约回归检查，不伪造失败。绿后才做小重构并复测。只提交本项列出的文件，绝不推送，提交前检查暂存区没有他人变更。
- 每个 `red` 和紧跟的 `green` 在同一 Bash 会话中运行；测试文件中的代码块按出现顺序追加，生产文件的类方法保留开头缩进，`red` **只执行到预期失败**，不要把下文整段当一个脚本执行。`green` 的预期是目标与全量均无失败、跳过或错误，随后生成一次本地提交。文档和纯只读检查无需人为造红。

### 0. 隔离环境与否决性验证

- [ ] 0.1（3 分钟）在仓库根启动 Bash，准备隔离测试副本。仅在实施期构建，不使用生产安装的 launcher 做开发同步，不在宿主 checkout 运行安装。预期 `v1.1.0`、`22.8`、pytest 可用；若 PM 不可用，按副本中 `pm/build_env.py --help` 排查，禁止往运行中 Hermes 环境 pip install。

```bash
export ROOT="$PWD" H0="$HOME/.hermes/hermes-agent"
export LAB="$(mktemp -d "${TMPDIR:?}/ttr.XXXXXX")"
export H="$LAB/hermes" PY="$LAB/venv/bin/python" REV=064c0c9df2d1df27a813b5978bcd11fd757dcb2d
export BOOT="$HOME/.hermes/tools/python-3.14.9+20261021-darwin-arm64/bin/python3"
test "$(git -C "$H0" rev-parse HEAD)" = "$REV" && git clone -q --local --no-hardlinks --no-checkout "$H0" "$H"
git -C "$H" checkout --detach "$REV" && git -C "$H" describe --tags --exact-match
(cd "$H" && "$BOOT" -m pm.build_env --source . --out "$LAB/venv" --group dev --group test --all-extras)
mkdir -p "$LAB/user" "$LAB/state" tests telegram_task_router scripts docs
lab() { env -i PATH="$LAB/venv/bin:$PATH" HOME="$LAB/user" HERMES_HOME="$LAB/state" TMPDIR="$LAB" H="$H" PYTHONPATH="$ROOT:$H" PYTHONDONTWRITEBYTECODE=1 "$PY" "$@"; }
lab -c 'import pytest, telegram, websockets; print(telegram.__version__); assert telegram.__version__=="22.8"'
pt() { lab -m pytest -p no:cacheprovider -q --asyncio-mode=auto "$@"; }
red() { CASE="$1"; pt "$CASE"; }
green() { local msg="$1"; shift; pt "$CASE" && pt tests && git diff --cached --quiet && git add -- "$@" && git diff --cached --check && git commit -m "$msg" -- "$@"; }
```

- [ ] 0.2（3 分钟）在副本运行上游契约反证。以下测试应全部通过：空路由拒绝、无人工入站的 origin 被拒、后装 handler 在原生 handler 前、本地 CLI 会话拥有者可提交自动批准轮次而其他主体被拒；这不是插件通过验收。若失败，先查版本和上游行为。

```bash
(cd "$H" && pt tests/gateway/test_plugin_origin_injection_authority.py::test_origin_injection_is_refused_up_front_until_the_chat_holds_a_human_turn tests/gateway/test_plugin_message_injection.py::test_dispatch_rejects_unroutable_session tests/gateway/test_late_plugin_rewire.py::test_telegram_late_plugin_handler_precedes_core_catch_all tests/gateway/test_finite_unattended_wire_grant.py::test_only_the_local_cli_owner_may_submit_an_unattended_turn)
```

- [ ] 0.3（2 分钟）复核 `gateway/session.py` 的 key 构造和不同消息的碰撞。预期 `same-key: True`。只有当前版本真的支持“同一真实来源创建三个 key + 获取各自终态及发送回执”才重新评估注入方案；本计划不授予注入权限。

```bash
lab - <<'PY'
from gateway.session import SessionSource, build_session_key
from gateway.config import Platform
keys = {build_session_key(SessionSource(Platform.TELEGRAM,'-20',chat_type='group',user_id='4',thread_id='75',message_id=str(i)),profile='qa-dev') for i in (11,12,13)}
print('same-key:',len(keys)==1)
assert len(keys)==1
PY
```

### 1. 先验证最大风险：真实 Session 与并发，不先写队列

- [ ] 1.1（4 分钟）`tests/test_runtime.py` 先写下列 RED，Task ID 与 Session ID 并非同一概念。`red tests/test_runtime.py::test_bind` 预期 `find_spec` 为空（模块已存在则缺 `bind`）。此时 `telegram_task_router/` 可作 namespace package。

```python
import asyncio
from types import SimpleNamespace as NS
import pytest

async def test_bind(tmp_path):
    from importlib.util import find_spec
    import telegram_task_router
    assert find_spec('telegram_task_router.compat_v110') is not None
    from telegram_task_router import compat_v110 as v
    assert hasattr(v, 'bind')
    calls = []
    async def rpc(method, **kw):
        calls.append((method, kw))
        return {'stored_session_id':'local-1', 'session_id':'local-1'}
    c = NS(rpc=rpc)
    assert await v.bind(c,tmp_path,'t',None) == 'local-1'
    assert await v.bind(c,tmp_path,'t','local-1') == 'local-1'
    assert calls[0][1]['request_id']=='t' and calls[0][1]['toolsets']==[]
    assert calls[1] == ('session.resume',{'session_id':'local-1'})
    with pytest.raises(RuntimeError):
        await v.bind(c,tmp_path,'t','another')
```

GREEN 新建 `telegram_task_router/compat_v110.py`：

```python
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

async def bind(client, data, task, previous):
    if previous is None:
        cwd = data / 'work' / task
        cwd.mkdir(parents=True, exist_ok=True, mode=0o700)
        snap = await client.rpc('session.create', request_id=task, source='oneshot',
                                cwd=str(cwd.resolve()), toolsets=[])
    else:
        snap = await client.rpc('session.resume', session_id=previous)
    sid = snap['stored_session_id']
    if not isinstance(sid, str) or not sid or sid != snap['session_id'] or previous not in (None, sid):
        raise RuntimeError('session mismatch')
    return sid
```

`green 'feat: bind tasks to stable Gateway session IDs' tests/test_runtime.py telegram_task_router/compat_v110.py`

- [ ] 1.2（4 分钟）`tests/test_runtime.py` 追加回执验证，`red tests/test_runtime.py::test_receipt` 预期缺 `answer`。不以提交成功、非本轮事件或正在生成的文本作为完成。

```python
async def test_receipt():
    from telegram_task_router import compat_v110 as v
    assert hasattr(v,'answer')
    seen=[]
    async def rpc(method, **kw):
        seen.append((method,kw))
        if method=='prompt.submit':
            return {'admission_id':'a'}
        return {'ref':{'session_id':'s'},'admission_id':'a','status':'terminal',
                'outcome':'completed','result':{'final_response':'OK'}}
    save=[]
    c=NS(rpc=rpc,events=asyncio.Queue())
    assert await v.answer(c,'s','i','hello',save.append)=='OK'
    assert save==['a'] and seen[0][1]['input_id']=='i'
    assert seen[0][1]['finite'] is True and seen[0][1]['unattended'] is True
    assert seen[1]==('prompt.receipt',dict(session_id='s',admission_id='a',include_result=True))
    with pytest.raises(RuntimeError):
        await v.answer(c,'wrong','j','hello',save.append)
```

GREEN 追加 `telegram_task_router/compat_v110.py`。每轮独立连接；只按 receipt 取终态；消费事件只是为了避免连接背压，不能直接发其中的数据。`unknown`、拒绝、丢失结果均不自动再提交。

```python
async def answer(client, sid, input_id, text, save):
    ack = await client.rpc('prompt.submit', session_id=sid, input_id=input_id,
                           text=text, finite=True, unattended=True)
    aid = ack['admission_id']
    save(aid)
    while True:
        row = await client.rpc('prompt.receipt', session_id=sid, admission_id=aid, include_result=True)
        if row['ref']['session_id'] != sid or row['admission_id'] != aid:
            raise RuntimeError('receipt mismatch')
        if row['status'] == 'terminal':
            result = row.get('result') or {}
            out = result.get('final_response')
            if (row['outcome'] != 'completed' or result.get('failed') or result.get('interrupted')
                    or result.get('completed') is False or result.get('unsaved')
                    or not isinstance(out,str) or not out.strip()):
                raise RuntimeError('turn did not complete')
            return out
        if row['status'] not in ('queued','started'):
            raise RuntimeError('uncertain admission')
        for _ in range(512):
            if client.events.empty():
                break
            frame = client.events.get_nowait()
            if isinstance(frame, Exception):
                raise frame
        await asyncio.sleep(0.35)
```

`green 'feat: await only the submitted admission receipt' tests/test_runtime.py telegram_task_router/compat_v110.py`

- [ ] 1.3（3 分钟）`tests/test_runtime.py` 追加 Profile 与宿主校验。`red tests/test_runtime.py::test_owner` 预期缺 `owner`。

```python
def test_owner(tmp_path):
    from telegram_task_router import compat_v110 as v
    assert hasattr(v,'owner')
    home=tmp_path/'profiles'/'qa-dev'
    ep=NS(profile_id=str(home), control_home=str(tmp_path), sessions_only=False)
    a=NS(receipt=NS(state='ready',endpoint=ep),ticket='fixture')
    assert v.owner(home,a) is ep
    ep.profile_id=str(tmp_path)
    with pytest.raises(RuntimeError):
        v.owner(home,a)
```

GREEN 追加 `telegram_task_router/compat_v110.py`：

```python
def owner(home, attached):
    e = attached.receipt.endpoint
    if (attached.receipt.state != 'ready' or not attached.ticket or not e or e.sessions_only
            or home.name != 'qa-dev' or home.parent.name != 'profiles'
            or Path(e.profile_id).resolve() != home.resolve() or not e.control_home
            or Path(e.control_home).resolve() != home.parent.parent.resolve()):
        raise RuntimeError('not the serving qa-dev multiplexer')
    return e
```

`green 'feat: refuse a foreign or standalone gateway owner' tests/test_runtime.py telegram_task_router/compat_v110.py`

- [ ] 1.4（5 分钟）建立**仅测试**的回环模型和两个临时 Profile。`tests/test_mux.py` 新建如下；只复用固定版本测试夹具，不把它们打入 ZIP。`red tests/test_mux.py::test_real_parallel` 预期缺 `connect`，不是守护进程、网络或依赖错误。

```python
import asyncio, json, os, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from tests.gateway.fixtures.local_recovery_probe import Model, daemon, child_env
from telegram_task_router import compat_v110 as v

class Peer(Model):
    def do_POST(self):
        import io
        body=self.rfile.read(int(self.headers['Content-Length']))
        req=json.loads(body)
        prompts=[str(m.get('content')) for m in req.get('messages',[]) if m['role']=='user']
        marker=next((k for k in ('TTR_A','TTR_B','TTR_C','TTR_NEXT') if prompts and k in prompts[-1]),None)
        if marker:
            self.server.probes[marker]=req
            if marker!='TTR_NEXT':
                self.server.barrier.wait(timeout=25)
        old=self.rfile
        try:
            self.rfile=io.BytesIO(body)
            super().do_POST()
        finally:
            self.rfile=old

async def test_real_parallel(tmp_path):
    assert hasattr(v,'connect')
    root=tmp_path/'state'; home=root/'profiles'/'qa-dev'; user=tmp_path/'user'
    user.mkdir(); root.mkdir(mode=0o700); home.mkdir(parents=True,mode=0o700)
    peer=ThreadingHTTPServer(('127.0.0.1',0),Peer)
    peer.requests=[]; peer.probes={}; peer.barrier=threading.Barrier(3)
    thread=threading.Thread(target=peer.serve_forever,daemon=True); thread.start()
    url=f'http://127.0.0.1:{peer.server_port}/v1'
    cfg={'gateway':{'multiplex_profiles':True},'model':{'provider':'custom','default':'fixture','base_url':url},
         'auxiliary':{'title_generation':{'enabled':False}},'platform_toolsets':{'cli':[]}}
    for directory in (home,root):
        (directory/'config.yaml').write_text(json.dumps(cfg))
    source=Path(os.environ['H'])
    env=child_env(); env.update(HOME=str(user),USERPROFILE=str(user),HERMES_HOME=str(root),
        PYTHONPATH=str(source),OPENAI_API_KEY='loopback-only',OPENAI_BASE_URL=url)
    async def turn(tag,prev=None):
        async with v.connect(home) as c:
            sid=await v.bind(c,home/'proof',tag,prev)
            text=await v.answer(c,sid,'input-'+tag,tag,lambda aid: None)
            assert tag in text
            return sid
    try:
        with daemon(source,root,env,barrier=False) as (_,d1):
            assert home.resolve() in {Path(x['home']).resolve() for x in d1['served_profiles']}
            ids=await asyncio.wait_for(asyncio.gather(*(turn('TTR_'+x) for x in 'ABC')),90)
            assert len(set(ids))==3 and not peer.barrier.broken
            assert set(peer.probes)=={'TTR_A','TTR_B','TTR_C'}
            assert all(not q.get('tools') for q in peer.probes.values())
        with daemon(source,root,env,barrier=False) as (_,d2):
            assert d1['instance_id']!=d2['instance_id']
            assert await asyncio.wait_for(turn('TTR_NEXT',ids[0]),60)==ids[0]
            history=json.dumps(peer.probes['TTR_NEXT']['messages'])
            assert 'TTR_A' in history and 'TTR_B' not in history and 'TTR_C' not in history
    finally:
        peer.shutdown(); peer.server_close(); thread.join(5)
```

- [ ] 1.5（3 分钟，承接 1.4 同一 RED）GREEN 在 `telegram_task_router/compat_v110.py` 追加。明确用 `start=False, recover=False`，不读环境中的远程 WS 地址；票据只在内存，由 Hermes 获取，不打印。`hermes_cli` 的 Python helpers 是内部实现，所用 RPC 是文档契约。

```python
@asynccontextmanager
async def connect(home):
    from hermes_cli.gateway_runtime_attach import attach_gateway
    from hermes_cli.gateway_client import GatewayClient, gateway_ws_target
    from websockets.asyncio.client import connect as ws_connect
    a = await asyncio.to_thread(attach_gateway, home, start=False, recover=False, timeout=5)
    ep = owner(home, a)
    url, protocols = gateway_ws_target(ep, a.ticket)
    async with ws_connect(url, subprotocols=protocols, proxy=None, max_size=8*1024*1024,
                          open_timeout=10, close_timeout=3) as ws:
        if ws.subprotocol != protocols[0]:
            raise RuntimeError('gateway protocol mismatch')
        async with GatewayClient(ws) as client:
            desc = (await client.rpc('runtime.describe'))['session_create']
            if 'oneshot' not in desc['sources'] or not {'toolsets','cwd'} <= set(desc['parameters']):
                raise RuntimeError('unsupported session policy')
            yield client
```

`green 'feat: prove three simultaneous sessions and cold resume on a real multiplexer' tests/test_mux.py telegram_task_router/compat_v110.py`

**门槛 A：** 三条真实推理请求必须同时越过屏障，不接受“asyncio 同时创建了三个协程”作为证明。临时 Gateway 死亡后第二个实例必须读取原 ID 与原 A 历史；无工具、无 B/C。上游 `tests/` 是包，本仓库 `tests/` **不要**添加 `__init__.py`。若该版返回字段不符，对照副本 `tui_gateway/contracts/canonical.py`、`hermes_cli/gateway_chat_view.py` 修订适配及测试；禁止把失败测例改成 mock 或 skip。达不到门槛即暂停后续实现。

### 2. 消息解析、持久化和并发

- [ ] 2.1（4 分钟）`tests/test_route.py` 新建下列测试。输入用 PTB 的 `parse_entity`，不要拿 UTF-16 offset 直接切 Python 字符串。`red tests/test_route.py::test_resolve` 预期缺 resolver。

```python
from importlib.util import find_spec
from types import SimpleNamespace as NS
from dataclasses import replace
import pytest

def test_resolve():
    assert find_spec('telegram_task_router.resolver')
    from telegram_task_router.resolver import resolve
    parent=NS(message_id=8,chat_id=-7,forum_topic_created=None)
    m=NS(chat_id=-7,message_id=9,text='😀 @QaBot 继续',entities=[NS(type='mention')],
         parse_entity=lambda e:'@QaBot',from_user=NS(id=4,is_bot=False),sender_chat=None,
         reply_to_message=parent,external_reply=None,quote=NS(text='@QaBot'))
    assert resolve(m,42,'qabot','75').parent==8
    assert resolve(m,42,'otherbot','75') is None
    m.entities=[]
    assert resolve(m,42,'qabot','75') is None
    m.entities=[NS(type='mention')]; parent.chat_id=-99
    assert resolve(m,42,'qabot','75').parent is None
    m.from_user.is_bot=True
    assert resolve(m,42,'qabot','75') is None
```

GREEN 新建 `telegram_task_router/resolver.py`。保留原文及 @；引用文本不是身份凭证，也不从陌生或跨域消息复制正文。

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Question:
    bot: int
    chat: int
    topic: str
    actor: int
    mid: int
    parent: int | None
    text: str

    @property
    def scope(self):
        return (self.bot,self.chat,self.topic,self.actor)

def resolve(m, bot, username, thread):
    user=m.from_user
    if not user or user.is_bot or m.sender_chat or not username:
        return None
    if m.text:
        text,entities,parse=m.text,m.entities,m.parse_entity
    elif getattr(m,'caption',None):
        text,entities,parse=m.caption,m.caption_entities,m.parse_caption_entity
    else:
        return None
    target='@'+username.lstrip('@').casefold()
    if not any(e.type=='mention' and parse(e).casefold()==target for e in entities or ()):
        return None
    p=m.reply_to_message
    local=(p and not m.external_reply and p.chat_id==m.chat_id and not p.forum_topic_created)
    return Question(bot,m.chat_id,str(thread or ''),user.id,m.message_id,
                    p.message_id if local else None,text)
```

`green 'feat: resolve explicit mentions and native Telegram reply IDs' tests/test_route.py telegram_task_router/resolver.py`

- [ ] 2.2（5 分钟）`tests/test_route.py` 追加。`red tests/test_route.py::test_claim` 预期缺 store。一个 Profile 一个文件，跨用户引用默认新建；一条消息只有一个所有者，不把发件人当消息唯一键。

```python
def sample(i=10,parent=None):
    from telegram_task_router.resolver import Question
    return Question(42,-7,'75',4,i,parent,'@QaBot hello')

def test_claim(tmp_path):
    assert find_spec('telegram_task_router.store')
    from telegram_task_router.store import Store
    s=Store(tmp_path); a=s.claim(sample()); b=s.claim(sample(11))
    assert a and b and a!=b and s.claim(sample()) is None
    assert s.claim(sample(12,10))==a==s.claim(sample(13,12))
    assert s.claim(sample(14,404)) not in (a,b)
    for i,change in enumerate((dict(bot=43),dict(chat=-9),dict(topic='76'),dict(actor=9)),20):
        assert s.claim(replace(sample(i,10),**change)) not in (a,b,None)
```

GREEN 新建 `telegram_task_router/store.py`。单实例同一事件循环、小事务、无网络等待；只存标识和状态不存正文。SQLite 索引字段 `bot,chat,mid` 对同 Bot 聊天唯一，`topic,actor` 是继续会话的授权边界。严格禁止 `INSERT OR REPLACE` 把其他任务抢过来。

```python
import sqlite3, uuid
from contextlib import contextmanager

class Store:
    def __init__(self, data):
        data.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.data=data
        self.path=data/'router.sqlite3'
        with self.tx() as db:
            if db.execute('PRAGMA user_version').fetchone()[0] not in (0,1):
                raise RuntimeError('schema not supported')
            db.execute('CREATE TABLE IF NOT EXISTS task(id TEXT PRIMARY KEY,sid TEXT UNIQUE,root INTEGER NOT NULL)')
            db.execute("""CREATE TABLE IF NOT EXISTS msg(
                bot INTEGER,chat INTEGER,topic TEXT,actor INTEGER,mid INTEGER,
                task TEXT NOT NULL REFERENCES task(id),direction TEXT,anchor INTEGER,
                state TEXT,aid TEXT,PRIMARY KEY(bot,chat,mid))""")
            db.execute('PRAGMA user_version=1')
        self.path.chmod(0o600)

    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path, timeout=0.15)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db
        finally:
            db.close()

    def claim(self,q):
        with self.tx() as db:
            if db.execute('SELECT 1 FROM msg WHERE bot=? AND chat=? AND mid=?',(q.bot,q.chat,q.mid)).fetchone():
                return None
            row=db.execute('SELECT task FROM msg WHERE bot=? AND chat=? AND topic=? AND actor=? AND mid=?',
                           (*q.scope,q.parent)).fetchone()
            task=row[0] if row else uuid.uuid4().hex
            if not row:
                db.execute('INSERT INTO task(id,root) VALUES(?,?)',(task,q.mid))
            db.execute("INSERT INTO msg VALUES(?,?,?,?,?,?,'in',?,'queued',NULL)",
                       (*q.scope,q.mid,task,q.parent))
            return task
```

`green 'feat: claim Telegram messages atomically per scope' tests/test_route.py telegram_task_router/store.py`

- [ ] 2.3（4 分钟）`tests/test_route.py` 追加。`red tests/test_route.py::test_reopen` 预期缺 `pin`。覆盖每个出站段、重开文件和拒绝错误绑定。

```python
def test_reopen(tmp_path):
    from telegram_task_router.store import Store
    s=Store(tmp_path); q=sample(); t=s.claim(q)
    assert hasattr(s,'pin')
    s.pin(t,'s1'); s.mark(q,'submitted','a1')
    s.sent(q,t,50); s.sent(q,t,51); s.mark(q,'done')
    s=Store(tmp_path)
    for parent in (10,50,51):
        assert s.claim(sample(100+parent,parent))==t
    assert s.sid(t)=='s1'
    with pytest.raises(RuntimeError): s.pin(t,'s2')
    with s.tx() as db:
        assert db.execute('SELECT state,aid FROM msg WHERE mid=10').fetchone()==('done','a1')
```

GREEN 追加到 `telegram_task_router/store.py` 的 `Store` 类内：

```python
    def sid(self,t):
        with self.tx() as db:
            return db.execute('SELECT sid FROM task WHERE id=?',(t,)).fetchone()[0]

    def pin(self,t,sid):
        with self.tx() as db:
            if db.execute('UPDATE task SET sid=? WHERE id=? AND (sid IS NULL OR sid=?)',(sid,t,sid)).rowcount!=1:
                raise RuntimeError('cannot move session')

    def mark(self,q,state,aid=None):
        with self.tx() as db:
            n=db.execute("UPDATE msg SET state=?,aid=coalesce(?,aid) WHERE bot=? AND chat=? AND mid=? AND direction='in'",
                         (state,aid,q.bot,q.chat,q.mid)).rowcount
            if n!=1: raise RuntimeError('missing question')

    def sent(self,q,t,mid):
        with self.tx() as db:
            db.execute("INSERT INTO msg VALUES(?,?,?,?,?,?,'out',?,'sent',NULL)",(*q.scope,mid,t,q.mid))
```

`green 'feat: persist logical sessions and every outbound anchor' tests/test_route.py telegram_task_router/store.py`

- [ ] 2.4（4 分钟）`tests/test_lanes.py` 新建。`red tests/test_lanes.py::test_fifo` 预期缺 lanes。用事件屏障而非睡眠测重叠；A2 在 B、C 之前进入，不能抢走并发名额。

```python
import asyncio
from importlib.util import find_spec

async def test_fifo():
    assert find_spec('telegram_task_router.lanes')
    from telegram_task_router.lanes import Lanes
    l=Lanes(3); start=[]; full=asyncio.Event(); release=asyncio.Event()
    async def work(k):
        start.append(k)
        if len(start)==3: full.set()
        await release.wait()
    for key in ('A1','A2','A3','B1','C1','D1'):
        l.put(key[0],lambda k=key: work(k))
    await asyncio.wait_for(full.wait(),2)
    assert set(start)=={'A1','B1','C1'}
    release.set(); await asyncio.wait_for(l.join(),2)
    assert start.index('A1')<start.index('A2')<start.index('A3')
    assert 'D1' in start and not l.tasks and not l.locks
```

GREEN `telegram_task_router/lanes.py`：公平 `asyncio.Lock` 在 semaphore 外，保护到最后一次回执写库；提交接口只创建任务，不等待 Agent。单 Gateway loop 是前提，任务异常不能把自己之后的队列毒死。

```python
import asyncio, logging
from collections import Counter

class Lanes:
    def __init__(self,limit):
        self.gate=asyncio.Semaphore(limit)
        self.tasks=set(); self.locks={}; self.count=Counter(); self.closed=False

    def put(self,key,work):
        if self.closed: raise RuntimeError('closed')
        lock=self.locks.setdefault(key,asyncio.Lock())
        self.count[key]+=1
        async def run():
            async with lock, self.gate:
                await work()
        def finish(job):
            self.tasks.discard(job); self.count[key]-=1
            if not self.count[key]:
                del self.count[key],self.locks[key]
            if not job.cancelled() and (exc:=job.exception()):
                logging.getLogger(__name__).error('router worker: %s',type(exc).__name__)
        job=asyncio.create_task(run()); self.tasks.add(job); job.add_done_callback(finish)

    async def join(self):
        if self.tasks: await asyncio.gather(*tuple(self.tasks),return_exceptions=True)
```

`green 'feat: serialize each task without blocking sibling tasks' tests/test_lanes.py telegram_task_router/lanes.py`

- [ ] 2.5（3 分钟）`tests/test_lanes.py` 追加；`red tests/test_lanes.py::test_close` 预期缺 `close`。卸载先停止接收；运维必须先 drain，不依赖卸载回调完成投递。

```python
async def test_close():
    from telegram_task_router.lanes import Lanes
    l=Lanes(3); started=asyncio.Event()
    assert hasattr(l,'close')
    async def block():
        started.set(); await asyncio.Event().wait()
    l.put('A',block); l.put('A',block); await started.wait()
    l.close(); await asyncio.wait_for(l.join(),2)
    assert l.closed and not l.tasks and not l.locks
```

GREEN `telegram_task_router/lanes.py` 类内追加：

```python
    def close(self):
        self.closed=True
        for job in tuple(self.tasks):
            loop=job.get_loop()
            if not loop.is_closed(): loop.call_soon_threadsafe(job.cancel)
```

`green 'feat: stop queued router work on unload' tests/test_lanes.py telegram_task_router/lanes.py`

### 3. 回包、失败隔离、任务执行

- [ ] 3.1（4 分钟）`tests/test_delivery.py` 新建；`red tests/test_delivery.py::test_chunks` 预期缺 delivery。每段都显式 reply 本轮 ID；不允许 Telegram 在找不到原消息时退化为普通发送。只对 Telegram 明确拒绝的限流重试一次。

```python
from importlib.util import find_spec
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from telegram_task_router.resolver import Question
from telegram_task_router.store import Store

def q(mid=10,parent=None): return Question(42,-7,'75',4,mid,parent,'@QaBot hello')

async def test_chunks(tmp_path):
    assert find_spec('telegram_task_router.delivery')
    from telegram_task_router.delivery import deliver
    s=Store(tmp_path); a=s.claim(q()); s.claim(q(12,10))
    bot=NS(id=42,send_message=AsyncMock(side_effect=[NS(message_id=50),NS(message_id=51)]))
    await deliver(bot,s,q(12,10),a,'😀'*2001)
    calls=bot.send_message.await_args_list
    assert len(calls)==2 and ''.join(c.kwargs['text'] for c in calls)=='😀'*2001
    for c in calls:
        kw=c.kwargs; rp=kw['reply_parameters']
        assert rp.message_id==12 and rp.allow_sending_without_reply is False
        assert kw['chat_id']==-7 and kw['message_thread_id']==75
    assert s.claim(q(13,50))==a==s.claim(q(14,51))
```

GREEN 新建 `telegram_task_router/delivery.py`。按 2000 个 Unicode 码点保守分段（最多 4000 个 UTF-16 单元）。General topic 1 出站不传数字 1，见上游 `adapter.py:975`。

```python
import asyncio

async def deliver(bot,store,q,task,text):
    from telegram import ReplyParameters
    from telegram.error import RetryAfter
    if bot.id!=q.bot: raise RuntimeError('bot mismatch')
    for pos in range(0,len(text),2000):
        for attempt in range(2):
            try:
                msg=await bot.send_message(chat_id=q.chat,text=text[pos:pos+2000],parse_mode=None,
                    message_thread_id=None if q.topic in ('','1') else int(q.topic),
                    reply_parameters=ReplyParameters(message_id=q.mid,allow_sending_without_reply=False))
                break
            except RetryAfter as exc:
                if attempt: raise
                delay=exc.retry_after
                await asyncio.sleep(delay.total_seconds() if hasattr(delay,'total_seconds') else delay)
        store.sent(q,task,msg.message_id)
```

`green 'feat: anchor and index every Telegram reply chunk' tests/test_delivery.py telegram_task_router/delivery.py`

- [ ] 3.2（4 分钟）在 `tests/test_delivery.py` 追加。`red tests/test_delivery.py::test_run` 预期缺 router。每轮先持久化，再发模型请求；断线、超时或删除会话不可猜测完成，也不能重投到默认会话。

```python
async def test_run(tmp_path):
    assert find_spec('telegram_task_router.router')
    from telegram_task_router.router import Router
    s=Store(tmp_path); calls=[]
    async def execute(store,t,item):
        calls.append((t,item.mid,store.sid(t)))
        store.pin(t,'sid'); return 'answer'
    bot=NS(id=42,send_message=AsyncMock(side_effect=[NS(message_id=50),NS(message_id=51)]))
    r=Router(s,3,execute)
    t=r.accept(bot,q()); assert r.accept(bot,q()) is None
    assert r.accept(bot,q(12,10))==t
    await r.lanes.join()
    assert calls==[(t,10,None),(t,12,'sid')]
    assert s.claim(q(13,51))==t
```

GREEN 新建 `telegram_task_router/router.py`：

```python
import asyncio, logging
from .lanes import Lanes
from .delivery import deliver

class Router:
    def __init__(self,store,limit,execute):
        self.store=store; self.lanes=Lanes(limit); self.execute=execute

    def accept(self,bot,q,allowed=lambda: True):
        if self.lanes.closed or bot.id!=q.bot: return None
        if len(self.lanes.tasks)>=128: raise RuntimeError('queue capacity')
        t=self.store.claim(q)
        if t: self.lanes.put(t,lambda: self.run(bot,q,t,allowed))
        return t

    async def run(self,bot,q,t,allowed):
        state='uncertain'
        try:
            if not allowed():
                self.store.mark(q,'denied'); return
            self.store.mark(q,'starting')
            async with asyncio.timeout(900):
                text=await self.execute(self.store,t,q)
            if not allowed():
                self.store.mark(q,'withheld'); return
            state='delivery_unknown'; self.store.mark(q,'sending')
            async with asyncio.timeout(120):
                await deliver(bot,self.store,q,t,text)
            self.store.mark(q,'done')
        except asyncio.CancelledError:
            self.store.mark(q,state); raise
        except Exception as exc:
            self.store.mark(q,state)
            logging.getLogger(__name__).error('task=%s state=%s cause=%s',t,state,type(exc).__name__)
            if state=='uncertain' and allowed():
                async with asyncio.timeout(30):
                    await deliver(bot,self.store,q,t,'本轮未能确认完成；请联系管理员核对会话，不会自动重发。')
```

`green 'feat: bind intake to task execution and final delivery' tests/test_delivery.py telegram_task_router/router.py`

- [ ] 3.3（4 分钟）`tests/test_runtime.py` 追加实际调用链断言；`red tests/test_runtime.py::test_execute` 预期缺 execute。要求重开时已有未结束 admission 不得再提交；正常 FIFO 中上一轮已有终态。即使历史 Session 已删除也不能换一个 Session。

```python
async def test_execute(tmp_path,monkeypatch):
    from contextlib import asynccontextmanager
    from telegram_task_router import compat_v110 as v
    from telegram_task_router.store import Store
    from telegram_task_router.resolver import Question
    assert hasattr(v,'execute')
    q=Question(42,-7,'',4,1,None,'@QaBot test'); store=Store(tmp_path); t=store.claim(q)
    calls=[]
    async def rpc(method, **kw):
        calls.append(method)
        if method.startswith('session.'):
            return dict(stored_session_id='s',session_id='s',pending=[{'status':'unknown'}] if method=='session.resume' else [])
        assert store.sid(t)=='s'
        if method=='prompt.submit': return {'admission_id':'a'}
        return dict(ref={'session_id':'s'},admission_id='a',status='terminal',outcome='completed',result={'final_response':'yes'})
    @asynccontextmanager
    async def fake(home): yield NS(rpc=rpc)
    monkeypatch.setattr(v,'connect',fake)
    assert await v.execute(tmp_path,store,t,q)=='yes'
    with pytest.raises(RuntimeError): await v.execute(tmp_path,store,t,q)
    assert calls.count('prompt.submit')==1
```

GREEN `telegram_task_router/compat_v110.py` 在 `bind` 的 `sid = snap['stored_session_id']` **前**插入：

```python
    if snap.get('pending'):
        raise RuntimeError('unsettled prior admission')
```

同文件末尾追加：

```python
async def execute(home,store,task,q):
    async with connect(home) as client:
        sid=await bind(client,store.data,task,store.sid(task))
        store.pin(task,sid)
        return await answer(client,sid,f'ttr-{task}-{q.mid}',q.text,
                            lambda aid:store.mark(q,'submitted',aid))
```

`green 'feat: persist the session before submitting and refuse pending recovery' tests/test_runtime.py telegram_task_router/compat_v110.py`

- [ ] 3.4（3 分钟）`tests/test_delivery.py` 追加失败与超载回归，`red tests/test_delivery.py::test_overload` 预期没有可设的 `capacity`，测试中显式断言后才调用。同步排满时不要在 PTB 回调内等待空位。

```python
async def test_overload(tmp_path):
    from telegram_task_router.router import Router
    from telegram.error import NetworkError
    import pytest
    s=Store(tmp_path); bot=NS(id=42,send_message=AsyncMock(side_effect=NetworkError('fixture')))
    r=Router(s,3,AsyncMock(return_value='answer'))
    assert hasattr(r,'capacity')
    r.capacity=1; r.accept(bot,q())
    with pytest.raises(OverflowError): r.accept(bot,q(11))
    await r.lanes.join()
    assert bot.send_message.await_count==1
    with s.tx() as db:
        assert db.execute('SELECT mid,state FROM msg').fetchall()==[(10,'delivery_unknown')]
```

GREEN `telegram_task_router/router.py` 在 `class Router:` 内加入 `    capacity=128`，用下行替换原硬编码上限判断：

```python
        if len(self.lanes.tasks)>=self.capacity: raise OverflowError('queue capacity')
```

`green 'fix: refuse overload before creating an orphan task' tests/test_delivery.py telegram_task_router/router.py`

### 4. 接入原生 Telegram，保持授权与隔离

- [ ] 4.1（3 分钟）`tests/test_plugin.py` 新建。`red tests/test_plugin.py::test_config` 预期缺 manifest。默认无 Bot/Chat/User 时拒绝激活，先配置后启用；未启用时原生行为不变。配置只取数值 ID（从现有 Bot 信息、已批准的聊天与人员清单取，绝不取 token 或用户名猜 ID）。

```python
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, AsyncMock
import hermes_yaml as yaml
import telegram_task_router as pkg

def test_config():
    base=Path('telegram_task_router')
    assert (base/'plugin.yaml').is_file()
    meta=yaml.safe_load((base/'plugin.yaml').read_text())
    cfg=yaml.safe_load((base/'config.example.yaml').read_text())['plugins']['entries'][meta['name']]['settings']
    assert meta['name']=='telegram-task-router' and cfg['bot_id']==0
    assert cfg['max_parallel']==3 and not cfg['chat_ids'] and not cfg['user_ids']
    assert set(cfg)==set(meta['config_schema'])
```

GREEN 新建 `telegram_task_router/plugin.yaml`：

```yaml
name: telegram-task-router
version: 0.1.0
description: Route addressed Telegram questions to independent qa-dev Gateway sessions.
manifest_version: 2
api_version: 1
requires_hermes: '>=1.1.0,<1.1.1'
config_schema:
  bot_id: {type: int, default: 0, description: Telegram numeric bot ID}
  chat_ids: {type: list, default: [], description: Managed numeric Telegram chat IDs}
  user_ids: {type: list, default: [], description: Trusted numeric sender IDs}
  max_parallel: {type: int, default: 3, description: Number of concurrent task lanes}
```

`telegram_task_router/config.example.yaml`（只作说明，不复制覆盖 Profile 配置）：

```yaml
plugins:
  entries:
    telegram-task-router:
      settings:
        bot_id: 0
        chat_ids: []
        user_ids: []
        max_parallel: 3
```

`green 'feat: declare an opt-in profile-local plugin' tests/test_plugin.py telegram_task_router/plugin.yaml telegram_task_router/config.example.yaml`

- [ ] 4.2（4 分钟）`tests/test_plugin.py` 追加跨 Profile、失权、静音测试；`red tests/test_plugin.py::test_live` 预期缺 `live`。所有私有成员只许出现在 `compat_v110.py`。

```python
def pair(home):
    identity=NS(transport_profile='qa-dev',runtime_profile='qa-dev',multiplexed=True,
                runtime_home=home,authorization_home=home)
    runner=NS(_draining=False,_startup_restore_in_progress=False,
              _is_user_authorized_for_source=Mock(return_value=True),_mute_drops=Mock(return_value=False))
    adapter=NS(_owner_profile='qa-dev',gateway_runner=runner,_canonicalize=Mock(return_value=identity),
               _should_drop_delayed_delivery=Mock(return_value=False),_should_process_message=Mock(return_value=True))
    return adapter, NS(source=NS(),raw_message=NS())

def test_live(tmp_path):
    from telegram_task_router import compat_v110 as v
    assert hasattr(v,'live')
    a,e=pair(tmp_path)
    assert v.live(a,e,tmp_path)
    a.gateway_runner._mute_drops.return_value=True
    assert not v.live(a,e,tmp_path)
    a.gateway_runner._mute_drops.return_value=False
    a.gateway_runner._is_user_authorized_for_source.return_value=None
    assert not v.live(a,e,tmp_path)
    a.gateway_runner._is_user_authorized_for_source.return_value=True
    a._canonicalize.return_value.runtime_profile='other'
    assert not v.live(a,e,tmp_path)
```

GREEN `telegram_task_router/compat_v110.py` 追加：

```python
def owned(adapter):
    return getattr(adapter,'_owner_profile',None)=='qa-dev'

def live(adapter,event,home):
    from agent.estop import paused_reply
    r=adapter.gateway_runner
    i=adapter._canonicalize(event.source)
    return bool(owned(adapter) and i and i.multiplexed
        and i.transport_profile==i.runtime_profile=='qa-dev'
        and i.runtime_home.resolve()==i.authorization_home.resolve()==home.resolve()
        and not getattr(r,'_draining',False) and not getattr(r,'_startup_restore_in_progress',False)
        and not adapter._should_drop_delayed_delivery() and paused_reply() is None
        and adapter._should_process_message(event.raw_message)
        and r._is_user_authorized_for_source(event.source) is True and not r._mute_drops(event))
```

`green 'feat: enforce Telegram authorization and multiplex identity' tests/test_plugin.py telegram_task_router/compat_v110.py`

- [ ] 4.3（5 分钟）`tests/test_plugin.py` 追加；`red tests/test_plugin.py::test_intake` 预期缺 intake。验证显式 @、无 @ 引用、验证码、未获准用户和 hook 退回。只模拟边界，不用真实凭据。

```python
async def test_intake(tmp_path,monkeypatch):
    from telegram_task_router import compat_v110 as v
    from plugins.platforms.telegram import telegram_live_gates as gates
    assert hasattr(v,'intake')
    monkeypatch.setattr(gates,'authorization_ready',AsyncMock(return_value=True))
    a,e=pair(tmp_path); bot=NS(id=42,username='QaBot')
    m=NS(chat_id=-7,message_id=9,text='@QaBot test',entities=[NS(type='mention')],
         parse_entity=lambda x:'@QaBot',from_user=NS(id=4,is_bot=False),sender_chat=None,
         reply_to_message=None,external_reply=None)
    e.raw_message=m; e.text=m.text; e.source.thread_id=None; e.auto_skill=None
    a._is_user_authorized_from_message=Mock(return_value=True)
    a.consume_vault_code_reply=AsyncMock(return_value=False)
    a._current_bot_username=Mock(return_value='qabot')
    a._effective_message_thread_id=Mock(return_value=None)
    a._build_message_event=Mock(return_value=e)
    a.gateway_runner._hm_pre_gateway_dispatch_hook=AsyncMock(return_value=e)
    u=NS(message=m,update_id=1); take=Mock()
    await v.intake(a,u,bot,tmp_path,{4},take)
    assert take.call_count==1
    await v.intake(a,u,bot,tmp_path,{8},take)
    a.consume_vault_code_reply.return_value=True
    await v.intake(a,u,bot,tmp_path,{4},take)
    a.consume_vault_code_reply.return_value=False
    a.gateway_runner._hm_pre_gateway_dispatch_hook.return_value=None
    await v.intake(a,u,bot,tmp_path,{4},take)
    a.gateway_runner._hm_pre_gateway_dispatch_hook.return_value=e
    m.entities=[]; m.reply_to_message=NS(message_id=7,chat_id=-7,forum_topic_created=None)
    await v.intake(a,u,bot,tmp_path,{4},take)
    assert take.call_count==1
```

GREEN 追加 `telegram_task_router/compat_v110.py`。注册阶段不导入 PTB。hook 在 Profile 作用域内调用一次，skip 即停止，rewrite 只允许正文变化，不能借此切换地址；后台 `create_task` 继承此作用域。若检查到已有 topic 强制技能，不执行不同策略的本地任务。

```python
async def intake(adapter,update,bot,home,users,take):
    from dataclasses import replace
    from gateway.platforms.event import MessageType
    from gateway.run import _async_profile_runtime_scope
    from plugins.platforms.telegram.telegram_live_gates import authorization_ready
    from .resolver import resolve
    m=update.message
    if not m or not m.from_user or m.from_user.is_bot or m.sender_chat: return
    async with _async_profile_runtime_scope(home):
        if not await authorization_ready(adapter) or not adapter._is_user_authorized_from_message(m): return
        if m.text and await adapter.consume_vault_code_reply(m): return
        if m.from_user.id not in users or not adapter._should_process_message(m): return
        q=resolve(m,bot.id,adapter._current_bot_username(),adapter._effective_message_thread_id(m))
        if q is None: return
        event=adapter._build_message_event(m,MessageType.TEXT,update_id=update.update_id)
        event.allow_gateway_control=False
        event.text=q.text
        if event.auto_skill or not live(adapter,event,home): return
        original=event.source
        normalized_topic=str(original.thread_id or '')
        event=await adapter.gateway_runner._hm_pre_gateway_dispatch_hook(event,original)
        if (event is None or event.source is not original or not live(adapter,event,home)
                or not event.text or not event.text.strip()): return
        take(bot,replace(q,topic=normalized_topic,text=event.text),lambda:live(adapter,event,home))
```

`green 'feat: filter addressed human questions before Telegram batching' tests/test_plugin.py telegram_task_router/compat_v110.py`

- [ ] 4.4（5 分钟）`tests/test_plugin.py` 追加注册测试。`red tests/test_plugin.py::test_wire` 预期缺 register。PTB 初始化之前不能读 `app.bot.id`；在消息匹配时才核对，Bot 不符必须 **filter 返回 False** 而非 callback 内 return（后者会吞掉原生消息）。

```python
def context(home):
    cfg=dict(bot_id=42,chat_ids=[-7],user_ids=[4],max_parallel=3)
    return NS(get_config=cfg.get,register_platform_handler=Mock(),on_unload=Mock(),
              state=NS(sdk_data_dir=home/'plugin-data'/'telegram-task-router'))

def test_wire(tmp_path,monkeypatch):
    from telegram_task_router import compat_v110 as v
    assert hasattr(pkg,'register')
    from hermes_constants import set_hermes_home_override,reset_hermes_home_override
    home=tmp_path/'profiles'/'qa-dev'; home.mkdir(parents=True)
    tok=set_hermes_home_override(home)
    try:
        ctx=context(home); pkg.register(ctx)
        name,wire=ctx.register_platform_handler.call_args.args
        assert name=='telegram'
        a,_=pair(home); app=NS(add_handler=Mock(),bot=NS(id=42))
        a._owner_profile='other'; wire(app,a); app.add_handler.assert_not_called()
        a._owner_profile='qa-dev'; wire(app,a)
        assert app.add_handler.call_count==1 and app.add_handler.call_args.kwargs['group']==0
        assert ctx.on_unload.call_count==1
    finally: reset_hermes_home_override(tok)
```

GREEN 新建 `telegram_task_router/__init__.py`。只拦普通消息和编辑，不拦命令、论坛创建、callback_query、私有服务事件。不要在 Profile 外注册，不全局 monkeypatch。数据库和调度器在同一个注册实例复用；重连只替换收消息的应用，老任务不会发给另一只 Bot。

```python
import logging
from functools import partial
from . import compat_v110 as v
from .router import Router
from .store import Store

def register(ctx):
    from hermes_constants import get_hermes_home
    home=get_hermes_home().resolve()
    if home.name!='qa-dev' or home.parent.name!='profiles': return
    bid=ctx.get_config('bot_id',0); chats=ctx.get_config('chat_ids',[])
    users=ctx.get_config('user_ids',[]); n=ctx.get_config('max_parallel',3)
    if not (type(bid) is int and bid>0 and type(n) is int and 3<=n<=16
            and isinstance(chats,list) and chats and all(type(x) is int and x for x in chats)
            and isinstance(users,list) and users and all(type(x) is int and x>0 for x in users)):
        raise ValueError('router needs explicit numeric bot, chat and user IDs and 3..16 lanes')
    data=ctx.state.sdk_data_dir.resolve()
    if data!=home/'plugin-data'/'telegram-task-router': raise ValueError('unexpected data directory')
    router=Router(Store(data),n,partial(v.execute,home))
    def wire(app,adapter):
        if not v.owned(adapter): return
        from telegram.ext import MessageHandler,filters
        class Target(filters.MessageFilter):
            def filter(self,m):
                return (app.bot.id==bid and m.chat_id in chats and not router.lanes.closed
                        and m.chat.type in ('private','group','supergroup'))
        async def receive(update,context):
            if update.message is None: return
            try:
                await v.intake(adapter,update,context.bot,home,set(users),router.accept)
            except OverflowError:
                await update.message.reply_text('任务队列已满，请稍后重新 @。',do_quote=True)
            except Exception as exc:
                logging.getLogger(__name__).error('router intake: %s',type(exc).__name__)
        scope=(filters.UpdateType.MESSAGE | filters.UpdateType.EDITED_MESSAGE)
        app.add_handler(MessageHandler(scope & Target() & ~filters.COMMAND & ~filters.StatusUpdate.ALL,
                                       receive,block=True),group=0)
    ctx.register_platform_handler('telegram',wire)
    ctx.on_unload(router.lanes.close)
```

`green 'feat: register one scoped PTB group zero handler' tests/test_plugin.py telegram_task_router/__init__.py`

注意：当受管聊天中另有用户也需沿用原生 Bot、或有依赖无 @ 文本答复的交互流程时，当前严格策略会拦截；先在单独测试群验收，不能默默扩大受管范围。`Target` 只选这些聊天，Telegram 原生消息之外的状态更新仍由宿主处理。

- [ ] 4.5（4 分钟）在 `tests/test_plugin.py` 添加真实 PTB 首匹配回归。这里是集成验证，不再改生产代码；如失败先记录 RED 再修改最小过滤条件，提交时将实际修复的文件显式加入 `green` 参数。`pt tests/test_plugin.py::test_ptb` 预期通过。使用真实 `telegram.Update` 和 `MessageHandler.check_update`，网络发送独立测试。

```python
def test_ptb(tmp_path):
    from telegram import Update
    from telegram.ext import filters,MessageHandler
    from hermes_constants import set_hermes_home_override,reset_hermes_home_override
    home=tmp_path/'profiles'/'qa-dev'; home.mkdir(parents=True)
    tok=set_hermes_home_override(home)
    try:
        ctx=context(home); pkg.register(ctx); wire=ctx.register_platform_handler.call_args.args[1]
        a,_=pair(home); app=NS(add_handler=Mock(),bot=NS(id=42)); wire(app,a)
        router=app.add_handler.call_args.args[0]
        core=MessageHandler(filters.ALL,AsyncMock())
        def first(chat,text,kind):
            entity={'type':kind,'offset':0,'length':len(text.split()[0])}
            m={'chat':{'type':'supergroup','id':chat},'from':{'id':4,'first_name':'x','is_bot':False},
               'date':1,'message_id':9,'text':text,'entities':[entity]}
            u=Update.de_json({'update_id':101,'message':m},None)
            return next(h for h in (router,core) if h.check_update(u))
        assert first(-7,'@QaBot hello','mention') is router
        assert first(-7,'/help','bot_command') is core
        assert first(-8,'@QaBot hello','mention') is core
        app.bot.id=43
        assert first(-7,'@QaBot hello','mention') is core
    finally: reset_hermes_home_override(tok)
```

`CASE=tests/test_plugin.py::test_ptb; green 'test: verify PTB scope and native command passthrough' tests/test_plugin.py`

- [ ] 4.6（5 分钟）`tests/test_plugin.py` 补齐非目标 Profile、工具策略、私有 API 存在性检查；`pt tests/test_plugin.py::test_contract`。此为只读兼容性回归，若上游更名停止发布，不能删安全检查绕过。另执行 `lab -m hermes_cli.main plugins validate "$ROOT/telegram_task_router"`，预期校验返回 0；目录名若要求规范 ID，用 5.2 的 ZIP 解压目录执行最终门禁。

```python
def test_contract(tmp_path):
    from plugins.platforms.telegram.adapter import TelegramAdapter
    from gateway.run import GatewayRunner
    from hermes_cli.plugins import PluginContext
    from gateway.session_policy import build_policy
    from hermes_constants import set_hermes_home_override,reset_hermes_home_override
    for cls,names in [(TelegramAdapter,'_canonicalize _should_process_message _build_message_event _effective_message_thread_id _current_bot_username _is_user_authorized_from_message consume_vault_code_reply _should_drop_delayed_delivery'),
                      (GatewayRunner,'_hm_pre_gateway_dispatch_hook _is_user_authorized_for_source _mute_drops'),
                      (PluginContext,'register_platform_handler on_unload get_config')]:
        for name in names.split(): assert callable(getattr(cls,name,None)),name
    assert not build_policy({'source':'oneshot','toolsets':[]},{'platform_toolsets':{'cli':['terminal']}}).toolsets
    tok=set_hermes_home_override(tmp_path)
    try:
        ctx=context(tmp_path); pkg.register(ctx); ctx.register_platform_handler.assert_not_called()
    finally: reset_hermes_home_override(tok)
```

`CASE=tests/test_plugin.py::test_contract; green 'test: pin Hermes v1.1.0 admission and tool policy contracts' tests/test_plugin.py`

- [ ] 4.7（4 分钟）`tests/test_delivery.py` 追加组合回归：同一聊天三个新问题、A 在执行中被追问、交错完成、重新实例化插件后引用首个 Bot 回执。`pt tests/test_delivery.py::test_matrix` 必须通过。与 1.4 的真实 Gateway 实验合用；这个测试本身不证明模型并发。

```python
async def test_matrix(tmp_path):
    import asyncio
    from telegram_task_router.router import Router
    active=set(); full=asyncio.Event(); release=asyncio.Event(); sent=[]; seen=[]
    async def execute(s,t,x):
        assert t not in active
        active.add(t); seen.append((x.mid,t,s.sid(t)))
        s.pin(t,'s-'+t)
        if len(active)==3: full.set()
        if x.mid in (10,11,12): await release.wait()
        active.remove(t)
        return str(x.mid)
    async def send(**kw):
        mid=kw['reply_parameters'].message_id
        assert str(mid)==kw['text']; sent.append(mid)
        return NS(message_id=mid+100)
    bot=NS(id=42,send_message=send); r=Router(Store(tmp_path),3,execute)
    a=r.accept(bot,q(10)); r.accept(bot,q(13,10))
    b=r.accept(bot,q(11)); c=r.accept(bot,q(12))
    await asyncio.wait_for(full.wait(),2)
    assert active=={a,b,c} and len(active)==3 and not sent
    release.set(); await r.lanes.join()
    assert sorted(sent)==[10,11,12,13] and sent.index(10)<sent.index(13)
    r=Router(Store(tmp_path),3,execute)
    assert r.accept(bot,q(14,110))==a
    await r.lanes.join(); assert seen[-1]==(14,a,'s-'+a) and sent[-1]==14
```

`CASE=tests/test_delivery.py::test_matrix; green 'test: cover intake through restart and reply routing' tests/test_delivery.py`

**门槛 B：** 若 PTB 还有别的 group 0 handler 先匹配、启动时注册失败却恢复原行为、Profile 路由不一致、授权/暂停无法校验、任务引入未预期工具或动态共享记忆，停止灰度，先恢复原插件状态。不能只看 `plugins list` 判定生效。`_hm_admit_event` 可能进入原生启动重放，故这里只复用其受控子步骤，不能再调用 `_handle_message` 或 `adapter.handle_message()` 形成双执行。对照本版源码逐次复核。

- [ ] 4.8（5 分钟）把真实 Gateway 测试与插件的调度、消息映射、出站回执串起来。`tests/test_mux.py` 的 `test_real_parallel` 内把从 `async def turn(tag,prev=None):` 开始直到函数结尾的内容替换为下段（含清理）。该项是更强的集成回归，不引入新运行逻辑。`pt tests/test_mux.py::test_real_parallel` 应真实越过屏障，出站 3 条，重启后第 4 条关联 A，原物理话题 75 不变；否则先保留失败现场，不降级旧测试。

```python
    from functools import partial
    from types import SimpleNamespace as NS
    from telegram_task_router.store import Store
    from telegram_task_router.router import Router
    from telegram_task_router.resolver import Question
    data=home/'plugin-data'/'telegram-task-router'
    sent={}
    async def send(**kw):
        mid=kw['reply_parameters'].message_id
        assert kw['chat_id']==-7 and kw['message_thread_id']==75 and mid not in sent
        sent[mid]=kw['text']
        return NS(message_id=mid+100)
    bot=NS(id=42,send_message=send)
    def question(mid,tag,parent=None):
        return Question(42,-7,'75',4,mid,parent,'@QaBot TTR_'+tag)
    def make(): return Router(Store(data),3,partial(v.execute,home))
    try:
        with daemon(source,root,env,barrier=False) as (_,d1):
            assert home.resolve() in {Path(x['home']).resolve() for x in d1['served_profiles']}
            r=make()
            tasks=[r.accept(bot,question(mid,tag)) for mid,tag in enumerate('ABC',1)]
            await asyncio.wait_for(r.lanes.join(),90)
            ids=[r.store.sid(t) for t in tasks]
            assert all(ids) and len(set(ids))==3 and not peer.barrier.broken
            assert set(peer.probes)=={'TTR_A','TTR_B','TTR_C'}
            assert all(not req.get('tools') for req in peer.probes.values())
            assert set(sent)=={1,2,3}
            for mid,tag in enumerate('ABC',1):
                assert 'TTR_'+tag in sent[mid]
                history=json.dumps(peer.probes['TTR_'+tag]['messages'])
                assert all('TTR_'+other not in history for other in 'ABC' if other!=tag)
        with daemon(source,root,env,barrier=False) as (_,d2):
            assert d1['instance_id']!=d2['instance_id']
            r=make()
            assert r.accept(bot,question(4,'NEXT',101))==tasks[0]
            await asyncio.wait_for(r.lanes.join(),60)
            assert 'TTR_NEXT' in sent[4] and r.store.sid(tasks[0])==ids[0]
            history=json.dumps(peer.probes['TTR_NEXT']['messages'])
            assert 'TTR_A' in history and 'TTR_B' not in history and 'TTR_C' not in history
    finally:
        peer.shutdown(); peer.server_close(); thread.join(5)
```

`CASE=tests/test_mux.py::test_real_parallel; green 'test: join routing and delivery to the real multiplex restart probe' tests/test_mux.py`

### 5. 文档、安装包、版本回滚

- [ ] 5.1（3 分钟）用下列正文替换模板 `README.md`。创建 `docs/operations.md`，全文复制本计划标题“运维手册（写入 docs/operations.md）”之后至“验收记录表”之前的内容；保持里面的命令顺序，样例里不放真实 chat/user/bot ID。预期两个文件存在且含卸载说明。

```markdown
# telegram-task-router

仅适配 Hermes Agent v1.1.0 Multiplex Gateway 下的 qa-dev。受管聊天中新 @ 创建独立任务；在 Telegram 点回复一条提问或任意答复段并再次 @，继续原任务。未 @ 不执行。任务按发送人隔离，默认三路并发；每个结果回复本轮提问。

适用：可信成员的文字问答和媒体说明文字。路由轮次允许 YOLO 自动批准，不改变其他会话的审批策略；自动批准不授予工具。当前模板无工具，不是完整的原生 Telegram 工具会话；不支持附件分析、原生流式输出或用 /stop 操作某条路由任务。管理员须先验收身份、记忆与工具边界。重启保留消息关联，不保证未完成轮次自动重放。

源码位于 telegram_task_router/，安装目录名 telegram-task-router。安装、配置、升级、卸载与恢复见 docs/operations.md。发布构建：在固定版本开发环境执行 python scripts/build_zip.py，产物位于 dist/。自动化检查：在 PYTHONPATH 含仓库和固定 Hermes checkout、H 指向该 checkout 的隔离环境运行 python -m pytest -q --asyncio-mode=auto tests。不要使用生产 HOME 或真实令牌。
```

```bash
test -s README.md && test -s docs/operations.md && grep -q '卸载' docs/operations.md && git add -- README.md docs/operations.md && git commit -m 'docs: document task semantics and profile-only operations' -- README.md docs/operations.md
```

- [ ] 5.2（5 分钟）先建 `tests/test_zip.py`；`red tests/test_zip.py::test_zip` 预期无脚本。ZIP 白名单只发运行包、模板、README 和运维文档；测试保留在独立源码仓库，不携带用户数据、令牌、Git 元数据或 `.hermes`。

```python
from pathlib import Path
import subprocess,sys,zipfile

def test_zip(tmp_path):
    script=Path('scripts/build_zip.py').resolve()
    assert script.is_file()
    def build():
        subprocess.run([sys.executable,str(script),str(tmp_path)],check=True)
        return next(tmp_path.glob('*.zip'))
    z=build(); first=z.read_bytes(); assert build().read_bytes()==first
    with zipfile.ZipFile(z) as f:
        assert f.testzip() is None
        assert set(f.namelist())=={'telegram-task-router/'+name for name in
            ('__init__.py','plugin.yaml','config.example.yaml','resolver.py','store.py','lanes.py',
             'delivery.py','router.py','compat_v110.py','README.md','docs/operations.md')}
        f.extractall(tmp_path)
    from hermes_cli.plugins_loader import load_package
    assert callable(load_package(tmp_path/'telegram-task-router','ttr_zip_probe').register)
```

GREEN 新建 `scripts/build_zip.py`：

```python
from pathlib import Path
import sys,zipfile
import hermes_yaml as yaml

root=Path(__file__).resolve().parents[1]
src=root/'telegram_task_router'
meta=yaml.safe_load((src/'plugin.yaml').read_text())
name=meta['name']; assert name=='telegram-task-router'
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'dist'
out.mkdir(exist_ok=True,parents=True)
archive=out/f"{name}-{meta['version']}.zip"
files=['__init__.py','plugin.yaml','config.example.yaml','resolver.py','store.py','lanes.py',
       'delivery.py','router.py','compat_v110.py','README.md','docs/operations.md']
with zipfile.ZipFile(archive,'w') as z:
    for rel in sorted(files):
        base=root if rel in ('README.md','docs/operations.md') else src
        path=base/rel
        if path.is_symlink() or not path.resolve().is_relative_to(base.resolve()):
            raise ValueError(rel)
        info=zipfile.ZipInfo(name+'/'+rel,(2026,1,1,0,0,0)); info.external_attr=0o100644<<16
        z.writestr(info,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
print(archive)
```

`green 'build: create a reproducible allowlisted plugin ZIP' tests/test_zip.py scripts/build_zip.py`

- [ ] 5.3（3 分钟）从干净提交产生 ZIP，验证解压包而非源码目录；以下命令应显示 `Done testing`，校验器返回 0，SHA-256 校验 `OK`。任何扫描失败先复核，不加绕过选项，不提交 dist、测试数据库和本计划。

```bash
pt tests && lab scripts/build_zip.py
export ZIP="$ROOT/dist/telegram-task-router-0.1.0.zip"
lab -m zipfile -t "$ZIP" && lab -m zipfile -e "$ZIP" "$LAB/unpacked"
lab -m hermes_cli.main plugins validate "$LAB/unpacked/telegram-task-router"
(cd dist && shasum -a 256 telegram-task-router-0.1.0.zip > telegram-task-router-0.1.0.zip.sha256 && shasum -a 256 -c telegram-task-router-0.1.0.zip.sha256)
git diff --check && git -C "$H0" diff --exit-code
```

- [ ] 5.4（4 分钟）对临时 Profile 走一次装包、开关、换包、移除演练，不使用生产 CLI 别名。目标 `qa-dev` 是 `$LAB` 中同名目录。预期两次启用都能识别安装包、禁用并移除后 `other` 不变；若已产生插件数据，保留数据。下列命令测文件和 CLI 配置，不能单独证明进程中 handler 个数；后者通过第 4 节、上游 rewire 测试及第 6 节实聊验证。

```bash
export MOCK="$LAB/state/profiles/qa-dev" OTHER="$LAB/state/profiles/other"
mkdir -p "$MOCK/plugins" "$OTHER"
cp -R "$LAB/unpacked/telegram-task-router" "$MOCK/plugins/"
qa_lab() { lab -m hermes_cli.main -p qa-dev "$@"; }
qa_lab config set plugins.entries.telegram-task-router.settings.bot_id 42
qa_lab config set plugins.entries.telegram-task-router.settings.chat_ids '[-7]'
qa_lab config set plugins.entries.telegram-task-router.settings.user_ids '[4]'
qa_lab plugins enable telegram-task-router && qa_lab plugins list
qa_lab plugins disable telegram-task-router
mv "$MOCK/plugins/telegram-task-router" "$LAB/first-release"
cp -R "$LAB/unpacked/telegram-task-router" "$MOCK/plugins/"
qa_lab plugins enable telegram-task-router && qa_lab plugins disable telegram-task-router
qa_lab plugins remove telegram-task-router
test ! -e "$MOCK/plugins/telegram-task-router" && test ! -e "$OTHER/plugins/telegram-task-router"
(cd "$H" && pt tests/gateway/test_late_plugin_rewire.py::test_reloaded_directory_plugin_replaces_prior_native_handler_without_duplicates)
```

### 6. 人工验收（另行批准，非本轮动作）

- [ ] 6.1（3 分钟）先在授权的一个测试群、一个发送人启用。用 `docs/operations.md` 的 `audit` 记录基线，确认生产宿主的其他 Bot 仍 connected；先问一个无敏感内容的 canary，必须出现一条新 `in/done` 和对应的 `out/sent`，否则立刻停用。未授权群不发测试消息。
- [ ] 6.2（4 分钟）同一发送人、同一聊天、同一 topic，不引用连续发 `@实际Bot 暂记口令红杉，只答A收到`、`@实际Bot 暂记口令白鹭，只答B收到`、`@实际Bot 暂记口令青岩，只答C收到`。不用私密信息，口令每次验收换新。预期 `audit` 三个 task、三个 sid、回复锚点一一对应。另用需要较长输出的 A 重测，在其执行中发 B/C，A 不重定向。并行的确定性证据是 1.4 的三方屏障，不是三条消息回得快。
- [ ] 6.3（3 分钟）在 A 执行中依次引用 A 提问发 `@实际Bot 只复述本任务口令`、引用这条追问发 `@实际Bot 再复述一次`；引用 B 的机器人回复发同样问题。A 应连续收到红杉、红杉，B 只见白鹭。A 两轮必须各自锚到追问，查 `audit` 的 task 与 sid 没换。引用 C 回复但不 @，普通群聊、@ 其他 Bot 均零新增；再 @ 引用一个无关旧消息，应获得第四个 task。
- [ ] 6.4（3 分钟）在聊天禁止跨人继承，验证另一已批准用户引用 A 时创建新任务、非批准用户无新增；验证 General 与指定 topic、Bot 分段中间一段、未知引用和重复 update。重复 update 仅走离线 `pt tests/test_route.py`，不重放线上 update。核对聊天里 `/help` 和按钮仍由原生处理。
- [ ] 6.5（4 分钟）排空后仅 `hermes -p qa-dev gateway restart`，确认宿主 PID 不变，再引用旧 A 提问、旧 B 回复，验证 task、sid 与口令。完整进程死亡恢复只在 `$LAB` 的 `pt tests/test_mux.py::test_real_parallel` 测，不重启生产主进程。按手册灰度换包、回滚、卸载，确认受管聊天恢复原生行为，其他 Profile 未被断开。将真实验收日期、版本、测试节点、脱敏结果、未通过事项填入 `docs/acceptance.md`，不记录聊天正文、真实 ID、路径中凭据。`git add -- docs/acceptance.md && git commit -m 'docs: record verified release checks' -- docs/acceptance.md`；只有实际完成项目才标通过。

## 运维手册（写入 docs/operations.md）

### 前提与安装

路由任务按轮允许 YOLO，不需要执行任何全局 `approvals.mode` 设置。v1.1.0 只有本地凭据对应的 CLI 会话创建者能提交此类轮次（`gateway/session_finite.py:112-142`、`approval/gate.py:460-476`）。新建及重启后恢复均须验证同一合法主体；若返回 `invalid_params` 或授权拒绝，停止并核对接入身份，不换用范围更大的票据。

仅限本机 v1.1.0，宿主已管理 qa-dev；**先授权、再排空工作**。`gateway stop/start` 在此架构只停放/恢复命名 Profile，短时暂停其 Bot 与新调度；不是零停机。不得执行无 `-p` 的 gateway restart，不得重启其他 Profile、改 Telegram Token、开第二个消费者、设置全局 busy 模式或改原白名单。所有者必须确认用户清单、群内可见的数据和只做问答的工具边界。检查 Profile 中 Telegram 策略和第三方记忆/权限钩子；若不能证明不增加访问能力，停止上线。仅使用 `plugins.isolation: in_process` 已允许且批准信任此插件的环境，不自动降低隔离。

在仓库根目录执行下列 Bash。`read` 只输入非机密数字 ID 和数字 JSON 数组；不要输入任何令牌。校验和须与可信发布记录独立比对；检查 ZIP 清单只有 `telegram-task-router/` 下的白名单文件。先确认 `qa-dev` 是宿主实际服务的命名 Profile、没有独立进程，且没有另一插件抢占同范围 group 0。

```bash
umask 077
export QA="$HOME/.hermes/profiles/qa-dev" NAME=telegram-task-router
export DEST="$QA/plugins/$NAME" DATA="$QA/plugin-data/$NAME"
export RELEASE="$PWD/dist/telegram-task-router-0.1.0.zip"
qa() { hermes -p qa-dev "$@"; }
audit() {
  python3 -IB -c 'import json,pathlib; s=json.loads((pathlib.Path.home()/".hermes/gateway_state.json").read_text()); print(s["pid"],s["code_version"],s["gateway_state"],{k:v.get("state") for k,v in s["platforms"].items() if "telegram" in k})'
  if test -f "$DATA/router.sqlite3"; then
    sqlite3 -readonly -header -column "$DATA/router.sqlite3" 'SELECT m.mid,m.anchor,m.direction,m.state,substr(m.task,1,8) task,substr(t.sid,-10) sid FROM msg m JOIN task t ON t.id=m.task ORDER BY m.rowid DESC LIMIT 25;'
  fi
}
audit; qa gateway status; qa plugins list; qa config get telegram.require_mention
(cd "$(dirname "$RELEASE")" && shasum -a 256 -c "$(basename "$RELEASE").sha256")
unzip -Z1 "$RELEASE"
```

预期宿主 running、`qa-dev:telegram` connected、版本 1.1.0、mention true；校验 `OK`。设置 `STAGE` 为与目标同卷的新目录，避免直接覆盖运行文件。若任何一步失败停止，从对应状态执行下方恢复；不得继续下一条。只在可信安装包上使用解压命令。`qa plugins enable` 可能触发即时重载，必须先完成配置和权限审查。

```bash
test -d "$QA" && test ! -e "$DEST" && test ! -L "$DEST"
mkdir -p "$QA/plugins"
STAGE=$(mktemp -d "$QA/.ttr-stage.XXXXXX")
unzip -q "$RELEASE" -d "$STAGE" && qa plugins validate "$STAGE/$NAME"
read -r -p 'Bot 数字 ID: ' BOT_ID
read -r -p '已授权 chat ID JSON 数组: ' CHATS
read -r -p '已授权 user ID JSON 数组: ' USERS
qa gateway stop
mv "$STAGE/$NAME" "$DEST"
qa config set plugins.entries.telegram-task-router.settings.bot_id "$BOT_ID"
qa config set plugins.entries.telegram-task-router.settings.chat_ids "$CHATS"
qa config set plugins.entries.telegram-task-router.settings.user_ids "$USERS"
qa config set plugins.entries.telegram-task-router.settings.max_parallel 3
qa config get plugins.entries.telegram-task-router.settings
qa plugins enable telegram-task-router
qa gateway start
qa gateway status; qa plugins list; audit
```

人工核对设置中 ID 为整数或整数数组而非字符串，三路并发、仅授权目标、插件 enabled、Bot connected、宿主 PID 未变。此后仍要实测一条 canary 并读回映射；否则视为未安装成功。若首次启用失败，停放 qa-dev，禁用/移走新包再恢复 qa-dev，保留插件数据供调查。

### 升级与回滚

先通知测试人员停止发新消息，核对未决行（正常无输出），同时确认 qa-dev 无在途任务。未决行不能靠删除或重放“修复”。备份放在 Profile 的非插件目录并限制权限；不复制 `.env`、`state.db` 或其他 Profile。升级前把 `RELEASE` 指向审核过的新 ZIP，核对版本和兼容性；旧版本不能读新 schema 时禁止直接回退。

```bash
sqlite3 -readonly "$DATA/router.sqlite3" "SELECT state,count(*) FROM msg WHERE direction='in' AND state NOT IN ('done','denied','withheld') GROUP BY state;"
read -r -p '新 ZIP 绝对路径: ' RELEASE
(cd "$(dirname "$RELEASE")" && shasum -a 256 -c "$(basename "$RELEASE").sha256")
unzip -Z1 "$RELEASE"
STAGE=$(mktemp -d "$QA/.ttr-upgrade.XXXXXX")
unzip -q "$RELEASE" -d "$STAGE" && qa plugins validate "$STAGE/$NAME"
qa gateway stop
sqlite3 -readonly "$DATA/router.sqlite3" ".backup '$STAGE/before.sqlite3'"
sqlite3 -readonly "$STAGE/before.sqlite3" 'PRAGMA integrity_check; PRAGMA user_version;'
mv "$DEST" "$STAGE/previous" && mv "$STAGE/$NAME" "$DEST"
qa gateway start
qa plugins list; audit
```

预期 `ok`、旧 schema 1，测试原回复仍进原会话，无双响应。若验收失败且 schema 兼容，保持映射文件不变，使用同一 shell 的 `STAGE`：

```bash
qa gateway stop
test -d "$STAGE/previous" && mv "$DEST" "$STAGE/rejected" && mv "$STAGE/previous" "$DEST"
qa gateway start
qa plugins list; audit
```

若第二次移动前失败且 `DEST` 不存在，只将 `previous` 移回。若 schema 不兼容，保留新库和备份，停用插件；经确认无新写入或完成数据对账后才按该版迁移说明恢复，不能覆盖新数据。

### 卸载

排空并备份同上。禁用不等价于已移除 PTB 回调，故只停放并重新服务 qa-dev。先把非插件目录的数据做独立备份，不删除原 Hermes 会话。确认 CLI 的删除目标恰为本插件后才同意。

```bash
qa gateway stop
qa plugins disable telegram-task-router
qa plugins remove telegram-task-router
qa gateway start
test ! -e "$DEST" && qa plugins list
audit
```

确认没有新路由记录、原生问答恢复、其他 Bot 状态和宿主 PID 未变。保留 `$DATA` 和受限备份；不删映射、不改其他插件。需要彻底清除历史另行审批。

### 故障处理

`queued → starting → submitted → sending → done` 为成功路径，暂存正文只在内存。若进程突然退出，未完成行可能停在任一中间态；以 `audit` 和只读查询人工核对。对 `uncertain`、`delivery_unknown` 或遗留 `submitted`，只以该 sid/aid 的 `prompt.receipt` 及 Telegram 现场为依据；无回执、超时、已发送但写映射前崩溃不能自动重发。`denied`、`withheld` 表示执行前或发送前授权已变化。队列满时明确提示用户稍后重发；不得把失败消息重新交给默认 handler。无法复原时由用户另发不引用的新问题，不向群聊暴露原会话。不要贴出原始日志、ticket 或 Telegram 正文。

## 验收记录表

`docs/acceptance.md` 初始模板（只在实施时创建）。每行有命令/步骤和实测记录后才替换“待测”。

|标准|证据|结果|
|---|---|---|
|1 三任务同时执行|1.4 三方屏障、4.7–4.8 同群接入、6.2 实际 Bot|待测|
|2 新问题不中断、同任务 FIFO|2.4、3.2、4.7、6.2–6.3|待测|
|3 引用提问或任一答复续聊|2.2–2.3、3.1、6.3|待测|
|4 历史隔离、未 @ 静默、无越权|1.4 模型请求正文、2.1、4.2–4.6、6.3–6.4|待测|
|5 锚点、分段、无双发|3.1、3.4、4.7、6.1–6.4|待测|
|6 冷重启仍能复用|1.4/4.8 完整进程重启、2.3 重开库、6.5 命名 Profile 重连|待测|
|7 独立打包、升级、卸载|5.2–5.4、6.5，宿主 PID、其他 Bot 和核心源码对比|待测|

## 风险、取舍与发布前问题

1. **最大的取舍是本地会话策略。** 现版的本地会话接入能保留同一 Gateway/Profile 与逻辑 ID，但不是原生 Telegram 会话。YOLO 已允许；是否要求工具、MCP、技能自动匹配、流式输出或完整媒体功能等价仍须确认。若要求，1.4 只算技术验证，不应交付受限问答版。单独验证所需工具与会话隔离，不以开放 CLI 默认工具权限代替能力核对。
2. **可信边界。** 同一个 Profile 不能天然隔离长期记忆、文件系统、hook 和外部账号。群聊结果对全群可见，发送人分区只能防止借引用恢复他人历史。若要求共享任务或无需 @ 也能追问，先变更授权规则和测试，不扩大默认范围。
3. **崩溃语义。** 保证已提交的映射，不保证尚未提交给 Hermes 的内存队列重放。`update_admission.py:262-273` 对插件回调进入即视为接管；Telegram 发送和本地 SQLite 不是原子事务。要跨重启自动续跑或补发，需单独设计受保护的持久收件箱、终态对账和人工处理不确定回执，不许声称 exactly-once。
4. **容量与运维。** 一个 Profile 只允许一个运行中的路由器；禁止活跃时热换包。限制同时执行数量、总排队数和超时，不增加全局 Gateway 并发。上游供应商若限并发，回环测试正常也要报告线上限制。SQLite 小事务可能阻塞当前事件循环；测到忙锁或影响其他 Profile 就停止放量，另做单写入线程与压力回归。缺省不清历史；清理保留期、授权人员、首批 chat ID 和允许的暂挂窗口由负责人在部署前确认。
5. **独立交付。** 仓库源码、模板、全部自动化测试、运维文档、真实验收记录、`dist/telegram-task-router-0.1.0.zip` 与 `.sha256` 分别交付。未跑或未授权验证的项目始终写“待测”，不能把本计划中列出的预期当作实测结果。