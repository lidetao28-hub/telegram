# 隔离开发与复现

仅支持固定源码版本下验证，测试需要 Bash、Git、Python 3.11–3.14、Hermes PM 所需依赖、curl、回环端口和编译环境。本次使用 macOS / Python 3.14.9。以下命令从本仓库根执行。Hermes checkout 和临时目录路径按机器设置；不在生产安装目录做依赖同步。首次构建可能访问包源。所有集成实验使用临时 HOME，测试用的 Telegram Token 和模型凭据都是本地占位值，无需真实账号。

```bash
set -eu
ROOT=$PWD
H0="$HOME/.hermes/hermes-agent"
BOOT="$HOME/.hermes/tools/python-3.14.9+20261021-darwin-arm64/bin/python3"
LAB=$(mktemp -d "${TMPDIR:?}/ttr.XXXXXX")
H="$LAB/hermes"; PY="$LAB/testenv/bin/python"
mkdir -p "$LAB/user" "$LAB/state"
git clone --local --no-hardlinks --no-checkout "$H0" "$H"
git -C "$H" checkout --detach 064c0c9df2d1df27a813b5978bcd11fd757dcb2d
(cd "$H" && TMPDIR="$LAB" HERMES_HOME="$LAB/state" "$BOOT" -B -m pm.build_env --source . --out "$LAB/testenv" --python "$BOOT" --group dev --group test --extra telegram --extra discord)
lab() { env -i HOME="$LAB/user" HERMES_HOME="$LAB/state" H="$H" TMPDIR="$LAB" PYTHONPATH="$ROOT:$H" PYTHONDONTWRITEBYTECODE=1 PATH="$LAB/testenv/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" LANG=en_US.UTF-8 "$@"; }
pt() { lab PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$PY" -m pytest -p pytest_asyncio.plugin -p no:cacheprovider -q --tb=short "$@"; }
pt tests
lab ruff check --no-cache telegram_task_router tests scripts
lab ruff format --check --no-cache telegram_task_router tests scripts
lab "$PY" scripts/build_zip.py
(cd dist && shasum -a 256 telegram-task-router-0.2.2.zip > telegram-task-router-0.2.2.zip.sha256 && shasum -a 256 -c telegram-task-router-0.2.2.zip.sha256)
lab "$PY" -m zipfile -e dist/telegram-task-router-0.2.2.zip "$LAB/unpacked"
lab "$PY" -m hermes_cli.main plugins validate "$LAB/unpacked/telegram-task-router"
```

`pt tests --ignore=tests/test_mux.py --ignore=tests/test_wire.py` 是快速测试。`tests/test_wire.py` 使用临时目录打包并解压安装后，启动临时真实 Gateway、PTB、三次受控本地终端调用和 stdio MCP，两次启动间重新安装同一版本 ZIP，Bot API 与模型只使用回环测试端点；没有生产服务依赖。`tests/test_mux.py` 仅在夹具中创建旧版本 tool 会话，验证 0.2 原生 handoff；`tests/test_wire.py` 同时比较有无插件时原生 Skill 话题的投递、工具、身份和配置。退出时夹具只回收自己启动的 daemon。不要在 tests 下添加 `__init__.py`，同名 `tests.gateway` 属于 Hermes 夹具。

上游契约测试单独使用其 conftest 创建的临时 HERMES_HOME。不可把生产或实验的 HERMES_HOME 传入该套件；Hermes 会保护启动前的 Home。只启用本项目需要的 pytest-asyncio，可避免外部自动加载的 Hypothesis 在 Hermes 切换依赖路径后退出报错。

```bash
(cd "$H" && env -i HOME="$LAB/user" TMPDIR="$LAB" PYTHONPATH="$H" PYTHONDONTWRITEBYTECODE=1 PATH="$LAB/testenv/bin:/usr/local/bin:/usr/bin:/bin" LANG=en_US.UTF-8 "$PY" -m pytest -p no:cacheprovider -q tests/gateway/test_plugin_origin_injection_authority.py::test_origin_injection_is_refused_up_front_until_the_chat_holds_a_human_turn tests/gateway/test_plugin_message_injection.py::test_dispatch_rejects_unroutable_session tests/gateway/test_late_plugin_rewire.py::test_telegram_late_plugin_handler_precedes_core_catch_all tests/gateway/test_finite_unattended_wire_grant.py::test_only_the_local_cli_owner_may_submit_an_unattended_turn tests/gateway/test_late_plugin_rewire.py::test_reloaded_directory_plugin_replaces_prior_native_handler_without_duplicates)
```
