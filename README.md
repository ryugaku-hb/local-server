# local-server

简单的本地服务器：文件上传/下载/删除 + 简易 BBS。

默认只监听本机 `127.0.0.1`，供自己在本机使用；需要局域网共享时再显式放开（见 [3. 运行配置](#3-运行配置)）。

## 极速上手

```bash
# 仅首次使用
python3 -m venv venv            # 创建虚拟环境
source venv/bin/activate        # 激活虚拟环境（Linux/Mac）
pip install -r requirements.txt # 安装依赖（Flask + Werkzeug，版本已锁定）

# 再次使用
source venv/bin/activate        # 激活已存在的虚拟环境

# 启动服务器
python3 run.py
```

启动后会依次询问端口与最大上传大小，直接回车即使用默认值（5001 端口 / 500 MB）。

启动完成后访问 <http://127.0.0.1:5001/file/>，首页会重定向到文件模块。

## 文件结构

```text
local-server/
├── run.py                  # 应用启动入口：取运行时配置 → create_app → app.run
├── requirements.txt        # 依赖锁定（Flask / Werkzeug）
│
├── app/
│   ├── __init__.py         # 应用工厂 create_app()，注册蓝图、首页与 404 处理
│   │
│   ├── file/                       # 文件模块
│   │   ├── __init__.py             # 定义 file blueprint
│   │   ├── routes.py               # 路由注册（/file/...）
│   │   ├── handlers.py             # 上传、下载、删除的请求处理
│   │   ├── file_operations.py      # 文件保存/下载/删除的实际操作
│   │   ├── utils.py                # 文件名校验、路径解析、大小格式化等
│   │   └── templates/file/         # 文件模块独立模板
│   │
│   ├── bbs/                        # BBS 模块
│   │   ├── __init__.py             # 定义 bbs blueprint
│   │   ├── routes.py               # 路由注册（/bbs/...）
│   │   ├── handlers.py             # 发帖、删帖的请求处理
│   │   ├── models.py               # Post / PostModel，JSON 持久化
│   │   ├── static/                 # 模块自带 css / js
│   │   └── templates/bbs/          # 模块独立模板
│   │
│   ├── config/                     # 配置相关
│   │   ├── __init__.py             # 对外导出 Config 与 get_runtime_config
│   │   ├── config.py               # 配置类 + 启动前校验
│   │   ├── defaults.py             # 各项默认值（可被环境变量覆盖）
│   │   ├── runtime.py              # 主/子进程分别取运行时配置
│   │   └── cli.py                  # 交互式输入端口与上传大小限制
│   │
│   ├── static/                     # 公共静态资源（css / js）
│   └── templates/                  # 公共模板（base.html、flash 消息片段）
│
├── cache/                  # 运行时数据（已 ignore，不入版本库）
│   ├── file/uploads/       # 上传的文件
│   └── bbs/posts.json      # 帖子数据
│
├── venv/                   # Python 虚拟环境（已 ignore）
├── LICENSE
└── README.md
```

## 运行配置

所有配置项都在 `app/config/defaults.py` 里，可用环境变量覆盖：

| 环境变量                 | 默认值               | 说明                                                     |
| ------------------------ | -------------------- | -------------------------------------------------------- |
| `FLASK_HOST`             | `127.0.0.1`          | 监听地址。仅本机使用时保持默认                           |
| `FLASK_PORT`             | `5001`               | 监听端口。设置后启动时不再询问，直接使用该值             |
| `FLASK_DEBUG`            | `False`              | 调试模式。开启后会暴露 Werkzeug 交互式调试器             |
| `FLASK_MAX_CONTENT_LENGTH` | `500 * 1024 * 1024` | 单次请求体上限（字节）。设置后同样跳过询问              |
| `FLASK_SECRET_KEY`       | 随机生成             | 会话密钥。不设置时每次重启都会变，flash 消息与登录态会失效 |
| `UPLOAD_FOLDER`          | `cache/file/uploads` | 上传文件目录                                             |
| `BBS_DATA_FILE`          | `cache/bbs/posts.json` | 帖子数据文件                                           |

### 局域网共享

默认只监听本机。要让同一 WiFi 下的手机或其它电脑访问，启动前设置：

```bash
export FLASK_HOST=0.0.0.0
export FLASK_DEBUG=false      # 必须关闭
python3 run.py
```

`Config.validate()` 会拒绝「调试模式 + 对外监听」这个组合：如果 `FLASK_DEBUG=true` 且 `FLASK_HOST` 不是 `127.0.0.1` / `localhost`，启动会直接报错退出。原因是 Werkzeug 的调试器能查看源码和调用栈，暴露到局域网等于把服务器交出去。

注意：本项目**没有登录与鉴权**。放开监听后，局域网内任何人都能上传、下载、删除全部文件，也能删除任意帖子。只在可信网络（家里、自己的热点）里这么做。

## 安全相关

- **路径校验**：所有涉及上传目录的路径拼接都走 `app/file/utils.py` 的 `resolve_upload_path()`。它先拒绝空名、绝对路径和含 `..` / `/` / `\` 的名字，再对拼接结果做一次目录归属校验，确认没有跳出上传目录。新增文件操作时请复用这个函数，不要自己拼路径。
- **上传白名单**：`ALLOWED_EXTENSIONS` 只允许常见文档、图片、视频、压缩包等扩展名，改这里就能扩大或收紧范围。
- **无鉴权**：见上一节的说明。如需多人共用，至少应在前面挂一层反向代理做 Basic Auth。

## 开发与测试

```bash
pip install -r requirements-dev.txt   # pytest + ruff

ruff check .               # 静态检查（规则见 pyproject.toml）
python -m pytest           # 跑全部测试
python -m pytest -k bbs    # 只跑帖子相关的用例
```

`tests/` 下的用例通过 `conftest.py` 的夹具把上传目录与帖子数据指向临时目录，不会碰到 `cache/` 里的真实数据，可以随时重复运行。

新增功能时建议先补用例：路径守卫、扩展名白名单、帖子 ID 与删除逻辑都已经有覆盖，改动时能被立即发现。

### 在 VS Code 里启动

`.vscode/launch.json` 预置了五个启动项，打开左侧活动栏的 Run and Debug（`⌘⇧D`）或直接按 `F5` 即可：

| 启动项 | 用途 |
| --- | --- |
| 启动服务（调试） | 日常调试。关闭热重载，断点稳定 |
| 启动服务（热重载） | 改代码自动重启，适合调模板与样式 |
| 启动服务（局域网可访问） | 监听 `0.0.0.0`，供手机或其它电脑访问 |
| 运行全部测试 | 跑 `tests/` 全部用例，可在断点处查看变量 |
| 调试当前测试文件 | 只跑当前打开的那个测试文件 |

这些启动项都在 `env` 里写了 `FLASK_PORT` 与 `FLASK_MAX_CONTENT_LENGTH`，所以启动时不会再停下来要求输入端口和上传上限。

`.vscode/` 目前被 `.gitignore` 忽略，这些配置只在本机生效。如果想随仓库共享，删掉 `.gitignore` 里的 `.vscode` 那一行即可。

