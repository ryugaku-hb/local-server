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
├── requirements.txt        # 运行依赖全量锁定（含传递依赖）
│
├── app/
│   ├── __init__.py         # 应用工厂 create_app()，含日志配置、蓝图注册与 404/413/500 错误页
│   │
│   ├── file/                       # 文件模块
│   │   ├── __init__.py             # 定义 file blueprint
│   │   ├── views.py                # 蓝图定义 + 视图（列表/上传/下载/删除）
│   │   ├── handlers.py             # 列表页面组装、上传编排与结果汇总
│   │   ├── file_operations.py      # 文件保存/下载/删除的实际操作
│   │   ├── utils.py                # 文件名校验、路径解析、大小格式化等
│   │   └── templates/file/         # 文件模块独立模板
│   │
│   ├── bbs/                        # BBS 模块
│   │   ├── __init__.py             # 定义 bbs blueprint
│   │   ├── views.py                # 蓝图定义 + 视图（/bbs/...）
│   │   ├── handlers.py             # 取参数、调业务、翻成 flash 反馈
│   │   ├── service.py              # 字段校验、长度上限、默认署名、发帖流程
│   │   ├── repository.py           # SQLite 读写、分页查询、旧 JSON 导入
│   │   ├── models.py               # Post 数据类（to_dict / from_dict）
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
│   ├── utils.py                    # 公共小工具（容量格式化等）
│   ├── static/                     # 公共静态资源，base.html 统一引入
│   │   ├── vendor/pico.min.css     # Pico.css（v2.1.1，MIT，本地副本）
│   │   ├── css/                    # app.css（主题与组件）、flash-messages.css
│   │   └── js/                     # flash-messages.js、upload-form.js
│   └── templates/                  # 公共模板（base.html、error.html、flash 消息片段）
│
├── data/                   # 运行时数据（已 ignore，不进版本库；备份只需拷它）
│   ├── uploads/            # 用户上传的文件（不可再生）
│   ├── bbs/posts.db        # 帖子数据库（SQLite）
│   └── logs/app.log        # 运行日志（可再生，1MB 滚动保留 3 份）
│
├── .github/workflows/      # CI（ruff + pytest）
├── tests/                  # pytest 用例，file/ bbs/ config/ 与源码镜像
├── venv/                   # Python 虚拟环境（已 ignore）
├── LICENSE
└── README.md
```

## 前端

样式使用 [Pico.css](https://picocss.com) v2.1.1（MIT 许可），文件放在 `app/static/vendor/pico.min.css`，由 `base.html` 本地引用——**不依赖 CDN，断网也能正常显示**。

Pico 是「语义化」框架：写 `<h1>`、`<form>`、`<table>`、`<button>` 就自动有样式，不需要记类名。项目在它之上加了一层自己的主题与组件样式：

- `app/static/css/app.css`：主题变量（靛蓝主色、卡片/描边/阴影）、顶栏与页头、卡片、上传投放区、文件表格、按钮与错误页
- `app/static/css/flash-messages.css`：提示条外观
- `app/static/js/flash-messages.js`：提示条自动消失与关闭
- `app/static/js/upload-form.js`：上传框的拖放、多选清单、逐个移除与超限预检
- `app/bbs/static/css/styles.css`：留言板的写帖区、帖子列表、分页与正文折叠

改主题色只需动 `app.css` 顶部的 `--pico-primary` 几行，全站按钮、链接、高亮会一起变。没有构建步骤，改完刷新即可（Flask 会缓存已编译模板，改了模板要重启进程）。升级 Pico 只需要替换 `vendor/pico.min.css` 一个文件。

## 运行配置

所有配置项都在 `app/config/defaults.py` 里，可用环境变量覆盖：

| 环境变量                 | 默认值               | 说明                                                     |
| ------------------------ | -------------------- | -------------------------------------------------------- |
| `FLASK_HOST`             | `127.0.0.1`          | 监听地址。仅本机使用时保持默认                           |
| `FLASK_PORT`             | `5001`               | 监听端口。设置后启动时不再询问，直接使用该值             |
| `FLASK_DEBUG`            | `False`              | 调试模式。开启后会暴露 Werkzeug 交互式调试器             |
| `FLASK_MAX_CONTENT_LENGTH` | `500 * 1024 * 1024` | 单次请求体上限（字节）。设置后同样跳过询问              |
| `FLASK_SECRET_KEY`       | 随机生成             | 会话密钥。不设置时每次重启都会变，flash 消息与登录态会失效 |
| `UPLOAD_FOLDER`          | `data/uploads`       | 上传文件目录，默认锚定项目根                             |
| `BBS_DB_FILE`            | `data/bbs/posts.db`  | 帖子数据库文件，默认锚定项目根                          |
| `LOG_FILE`               | `data/logs/app.log`  | 日志文件。单文件 1 MB，保留 3 份历史                     |

### 数据在哪、怎么备份

所有运行时数据都在项目根的 `data/`：

```text
data/
├── uploads/        # 上传的文件（不可再生，最重要）
├── bbs/posts.db    # 帖子（SQLite）
└── logs/app.log    # 日志（可再生，删了会自动重建）
```

备份或换机器，**只拷 `data/` 就够了**；它不进版本库，也不会被 `git clean` 清掉。默认路径锚定在项目根，从任何目录启动都写回同一处；想放到外置盘，用环境变量覆盖 `UPLOAD_FOLDER` / `BBS_DB_FILE` / `LOG_FILE` 即可。

### 出错时看哪里

带状态码的错误页（404 / 413 / 500）都会写进 `data/logs/app.log`，格式是 `时间 级别 模块: 消息`。上传报「超过上限」、页面报「服务器出错了」时，先看这个文件最后几行；文件滚满后会自动存成 `app.log.1`、`app.log.2`。

### 帖子存在哪

帖子存在 `data/bbs/posts.db`（SQLite 单文件），发帖、删帖都是单行事务，列表按 `created_at` 倒序、每页 10 条，`?page=N` 翻页（越界或非法页码会自动夹到合法范围）。

如果历史上用过 `posts.json`：首次启动时若库里还没有帖子、而 `data/bbs/posts.json` 存在，会自动导入全部记录，然后把原文件改名为 `posts.json.migrated-<时间戳>` 留档（不会删除，确认无误后可自行清理）。

备份时不用停服务，`sqlite3 data/bbs/posts.db ".backup data/bbs/posts.backup.db"` 就能拿到一致快照。

### 上传时的同名文件

同名不会覆盖，也不会报错：第一个叫 `报告.pdf`，第二个落盘为 `报告(1).pdf`，第三个 `报告(2).pdf`，提示里会说「N 个同名文件已自动改名」。最多允许同一名字存在 100 份，超过会提示先清理。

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

`tests/` 下的用例通过 `conftest.py` 的夹具把上传目录、帖子数据与日志文件指向临时目录，不会碰到 `data/` 里的真实数据，可以随时重复运行。

`requirements.txt` 是**全量锁定**：除 Flask、Werkzeug 两个直接依赖，也把 Jinja2、MarkupSafe、itsdangerous、click、blinker 的版本一起钉住，换机器不会因为解析出别的版本而出现「我这儿能跑」。升级依赖后请同步回填这几个版本号。

推送 `dev` / `main` 或开 PR 时，`.github/workflows/ci.yml` 会自动跑 `ruff check` 和 `pytest`——本地忘了跑也能被兜住。

新增功能时建议先补用例：路径守卫、扩展名白名单、帖子 ID 与删除逻辑、错误页与日志落盘都已经有覆盖，改动时能被立即发现。`tests/` 与源码镜像：`tests/file/`、`tests/bbs/`、`tests/config/`，跨模块的错误页与全局夹具放在 `tests/` 根下。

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

