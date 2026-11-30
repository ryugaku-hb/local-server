# local-server

简单的本地服务器：文件上传/下载/删除/预览、搜索与批量操作 + 简易 BBS。

默认只监听 `127.0.0.1`，仅本机可访问；需要局域网共享时再显式放开（见 [运行配置](#运行配置)）。

## 极速上手

需要 Python 3.10 及以上（代码里用了 `str | None` 这类写法）。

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

在交互终端里直接运行时，会依次询问端口与最大上传大小，回车即用默认值（5001 端口 / 500 MB）；
已设置 `FLASK_PORT` / `FLASK_MAX_CONTENT_LENGTH`（VS Code 启动项、脚本、CI 都这么做）时直接采用配置值，不再提问。

启动完成后按提示的端口访问（默认 5001）：<http://127.0.0.1:5001/file/>；根路径 `/` 会重定向到文件模块。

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
│   │   ├── views.py                # 蓝图定义 + 视图（列表/上传/下载/删除/预览）
│   │   ├── handlers.py             # 列表页面组装、上传编排与结果汇总
│   │   ├── file_operations.py      # 文件保存/下载/删除/预览的实际操作
│   │   ├── utils.py                # 文件名校验、路径解析、大小格式化等
│   │   └── templates/file/         # 文件模块独立模板
│   │
│   ├── bbs/                        # BBS 模块
│   │   ├── __init__.py             # 定义 bbs blueprint
│   │   ├── routes.py               # 蓝图定义 + 视图（/bbs/...）
│   │   ├── handlers.py             # 取参数、调业务、翻成 flash 反馈
│   │   ├── service.py              # 字段校验、长度上限、默认署名、发帖流程
│   │   ├── repository.py           # SQLite 读写、分页查询、旧 JSON 导入
│   │   ├── models.py               # Post 数据类（to_dict / from_dict）
│   │   ├── device.py               # 从 UA 认出「设备 · 浏览器 版本」
│   │   ├── static/                 # 模块自带 css / js（含 post_form.js）
│   │   └── templates/bbs/          # 模块模板（含 _icons.html 图标宏）
│   │
│   ├── config/                     # 配置相关
│   │   ├── __init__.py             # 对外导出 Config 与 get_runtime_config
│   │   ├── config.py               # 配置类 + 启动前校验
│   │   ├── defaults.py             # 各项默认值（可被环境变量覆盖）
│   │   ├── runtime.py              # 主/子进程分别取运行时配置
│   │   └── cli.py                  # 交互式输入端口与上传大小限制
│   │
│   ├── utils.py                    # 公共小工具（容量格式化等）
│   ├── lan.py                      # 局域网地址识别（顶栏访问地址提示用）
│   ├── qr.py                       # 局域网地址二维码（/qr/lan.svg，本地生成）
│   ├── static/                     # 公共静态资源，base.html 统一引入
│   │   ├── vendor/pico.min.css     # Pico.css（v2.1.1，MIT，本地副本）
│   │   ├── css/                    # app.css（主题与组件）、flash-messages.css、motion.css（动效）
│   │   └── js/                     # flash（提示）、upload-form（上传）、panel-toggle（面板开合）、
│   │                               # file-list（局部刷新）、file-name-scroll（长名滚动）、scroll-memory（记滚动位）、
│   │                               # file-preview（图片/视频/PDF 全屏预览）
│   └── templates/                  # 公共模板（base.html、error.html、flash 消息片段）
│
├── data/                   # 运行时数据（已 ignore，不进版本库；备份只需拷它）
│   ├── uploads/            # 用户上传的文件（不可再生）
│   ├── bbs/posts.db        # 帖子数据库（SQLite）
│   └── logs/app.log        # 运行日志（可再生，1MB 滚动保留 3 份）
│
├── .github/workflows/      # CI（ruff + pytest）
├── tests/                  # pytest 用例，file/ bbs/ config/ 与源码镜像；跨模块用例在根下
├── venv/                   # Python 虚拟环境（已 ignore）
├── LICENSE
└── README.md
```

## 前端

样式使用 [Pico.css](https://picocss.com) v2.1.1（MIT 许可），文件放在 `app/static/vendor/pico.min.css`，由 `base.html` 本地引用——**不依赖 CDN，断网也能正常显示**。

Pico 是「语义化」框架：写 `<h1>`、`<form>`、`<table>`、`<button>` 就自动有样式，不需要记类名。项目在它之上加了一层自己的主题与组件样式：

- `app/static/css/app.css`：主题变量（靛蓝主色、卡片/描边/阴影）、顶栏与访问地址条、卡片与可折叠面板、上传投放区、文件表格、按钮与错误页
- `app/static/css/motion.css`：入场、局部替换、按钮反馈等纯 CSS 动效
- `app/static/css/flash-messages.css`：右下角浮层提示的外观与进度条
- `app/static/js/flash-messages.js`：浮层提示的服务端消息接管、自动消失与关闭
- `app/static/js/upload-form.js`：上传框的拖放、粘贴截图、多选清单、逐个移除与超限预检
- `app/static/js/panel-toggle.js`：上传卡与发帖卡的收起/展开，状态记在 sessionStorage
- `app/static/js/file-list.js`：删除文件的局部刷新（失败回退整页）
- `app/static/js/file-name-scroll.js`：桌面长文件名悬停横向滚动（手机端折行）
- `app/static/js/scroll-memory.js`：文件 / 留言板来回切换时记住滚动位置
- `app/static/js/file-preview.js`：图片、视频、PDF 的全屏预览浮层（左右切换、键盘、手机滑动）
- `app/static/js/lan-qr.js`：地址条二维码按钮与原生 `dialog` 浮层的打开/关闭
- `app/bbs/static/css/styles.css`：留言板的写帖区、按天分组的时间线、分页与正文折叠
- `app/bbs/static/js/post_form.js`：发帖的局部提交、校验提示、长文折叠与署名记忆

改主题色只需动 `app.css` 顶部的 `--pico-primary` 几行，全站按钮、链接、高亮会一起变。没有构建步骤，改完刷新即可（Flask 会缓存已编译模板，改了模板要重启进程）。升级 Pico 只需要替换 `vendor/pico.min.css` 一个文件。

## 运行配置

所有配置项都在 `app/config/defaults.py` 里，可用环境变量覆盖：

| 环境变量                 | 默认值               | 说明                                                     |
| ------------------------ | -------------------- | -------------------------------------------------------- |
| `FLASK_HOST`             | `127.0.0.1`          | 监听地址。仅本机使用时保持默认                           |
| `FLASK_PORT`             | `5001`               | 监听端口。设置后启动时不再询问，直接使用该值             |
| `FLASK_DEBUG`            | `False`              | 调试模式。开启后会暴露 Werkzeug 交互式调试器             |
| `FLASK_MAX_CONTENT_LENGTH` | `500 * 1024 * 1024` | 单次请求体上限（字节）。设置后同样跳过询问              |
| `FLASK_SECRET_KEY`       | 随机生成             | 会话签名密钥。不设置时每次重启都会变，重启前未读的 flash 提示会失效 |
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

备份或换机器，**只拷 `data/` 就够了**；它不进版本库，普通的 `git clean -fd` 也不会动它（只有 `-x` 才会连忽略文件一起删）。默认路径锚定在项目根，从任何目录启动都写回同一处；想放到外置盘，用环境变量覆盖 `UPLOAD_FOLDER` / `BBS_DB_FILE` / `LOG_FILE` 即可。

### 出错时看哪里

413（请求体超限）与 500（未处理异常）会写进 `data/logs/app.log`，格式是 `时间 级别 模块: 消息`；404 只返回错误页、不记日志，避免被扫描器刷满。文件滚满后会自动存成 `app.log.1`、`app.log.2`。

### 帖子存在哪

帖子存在 `data/bbs/posts.db`（SQLite 单文件），发帖、删帖都是单行事务，列表按 `created_at` 倒序、每页 10 条并按天分组，`?page=N` 翻页（越界或非法页码会自动夹到合法范围）。

如果历史上用过 `posts.json`：首次启动时若库里还没有帖子、而 `data/bbs/posts.json` 存在，会自动导入全部记录，然后把原文件改名为 `posts.json.migrated-<时间戳>` 留档（不会删除，确认无误后可自行清理）。

备份时不用停服务，`sqlite3 data/bbs/posts.db ".backup data/bbs/posts.backup.db"` 就能拿到一致快照。

### 帖子上的设备信息

发帖时会把 `User-Agent` 压成「设备 · 浏览器 版本」存进帖子（如 `macOS · Chrome 142`、`iPhone · Safari 18.1`），列表里显示成设备胶囊；它记录的是**发帖那一刻**的设备，不随访问者变化。旧帖子没有这个字段，就只显示署名、时间与 IP。数据库在启动时用 `ALTER TABLE` 自动补 `device` 列，不需要手工迁移。

### 上传时的同名文件

同名不会覆盖，也不会报错：第一个叫 `报告.pdf`，第二个落盘为 `报告(1).pdf`，第三个 `报告(2).pdf`，提示里会说「N 个同名文件已自动改名」。最多保留 100 份（原名 + `(1)`…`(99)`），再传同名会提示先清理。

### 搜索、筛选与批量操作

文件列表顶部可以按文件名搜索（大小写不敏感）、按图片/文档/表格等大类筛选、按上传时间或大小排序；每页 20 个，翻页会保留当前条件。搜索和筛选只影响展示，不会移动或删除文件。

勾选表格左侧复选框（表头可全选当前页）后，可以「打包下载」成一个 ZIP，或批量删除。打包会先逐个校验文件名和存在性，任何一个缺失就整体拒绝，不会下载到残缺压缩包；超过 32 MB 的归档会落到临时文件，不把整个上传目录读进内存。批量删除和单条删除一样会二次确认，完成后保留当前搜索、筛选与页码。

### 桌面端粘贴截图

在电脑上截完图，不用先存文件：光标不在输入框里时直接 `Ctrl / ⌘ + V`，剪贴板里的图片会加进上传清单，并自动展开上传卡。文件名按粘贴时间生成，如 `截图-20261130-153012.png`；一次粘贴多张会依次加 `-1`、`-2`。

- 只接收 `PNG / JPG / GIF`；WebP 等其它格式会提示「另存为 PNG / JPG 后再粘贴」
- 上传中或正在输入框、留言板正文里粘贴时不会抢粘贴，避免打断正常输入
- 粘贴只是把文件放进待上传清单，仍要点「上传」才会落盘

### 图片、视频与 PDF 预览

文件列表里能预览的类型仍显示原来的文件类型图标，图标右下角有一个小眼睛角标；点图标打开全屏浮层，支持左右切换（循环）、`←` / `→` 键、`Esc` 关闭，手机上图片可以左右滑动；顶部的「下载」入口仍然保留。

普通图片会等比缩放到屏幕内；高宽比超过 1.8 的长截图则按可读宽度铺开，在预览浮层里上下滚动查看，底部会提示「长图可上下滚动」，不会再把下半截裁掉。

- 预览白名单：`png / jpg / jpeg / gif`、`pdf`、`mp4 / mov`
- 其它类型（含 `txt`、`zip`、`svg`、`html`）不走预览，`/file/view/<文件名>` 会返回 415，避免把脚本或任意文本当网页执行
- 视频用 Range 响应，能拖进度条；`mov` 在部分 Chromium 浏览器里可能因编码不支持而放不了，浮层会提示改用下载
- PDF 用浏览器自带的查看器内嵌显示；如果浏览器不支持内嵌（常见于手机），点浮层右上角「新窗口」用系统查看器打开

### 局域网共享

默认只监听本机。要让同一 WiFi 下的手机或其它电脑访问，启动前设置：

```bash
export FLASK_HOST=0.0.0.0
export FLASK_DEBUG=false      # 必须关闭
python3 run.py
```

放开监听后，页面顶栏下方会多出一条「局域网访问 `http://<本机IP>:<端口>`」，手机或其它电脑照着输入即可；仍监听 `127.0.0.1` 时这条不显示（局域网本来就连不上）。

地址右边有一个二维码按钮：点开就是当前局域网地址的二维码，手机连同一个 Wi‑Fi，用相机扫一下就能打开，不用手输 IP。二维码由服务端用 `qrcode` 本地生成（`/qr/lan.svg`），不依赖任何外网服务；只监听本机时该路由直接 404。

`Config.validate()` 会拒绝「调试模式 + 对外监听」这个组合：如果 `FLASK_DEBUG=true` 且 `FLASK_HOST` 不是 `127.0.0.1` / `localhost`，启动会直接报错退出。原因是 Werkzeug 的调试器能查看源码和调用栈，暴露到局域网等于把服务器交出去。

注意：本项目**没有登录与鉴权**。放开监听后，局域网内任何人都能上传、下载、删除全部文件，也能删除任意帖子。只在可信网络（家里、自己的热点）里这么做。

## 安全相关

- **路径校验**：所有涉及上传目录的路径拼接都走 `app/file/utils.py` 的 `resolve_upload_path()`。它先拒绝空名、绝对路径和含 `..` / `/` / `\` 的名字，再对拼接结果做一次目录归属校验，确认没有跳出上传目录。新增文件操作时请复用这个函数，不要自己拼路径。
- **上传白名单**：`ALLOWED_EXTENSIONS` 只允许常见文档、图片、视频、压缩包等扩展名，改这里就能扩大或收紧范围。
- **预览白名单**：`PREVIEW_TYPES` 只放行图片、PDF 与 MP4/MOV，内联响应带 `X-Content-Type-Options: nosniff`；SVG、HTML、文本一律不内联，防止上传内容被当成页面脚本执行。
- **无鉴权**：见上一节的说明。如需多人共用，至少应在前面挂一层反向代理做 Basic Auth。

## 开发与测试

```bash
pip install -r requirements-dev.txt   # pytest + ruff

ruff check .               # 静态检查（规则见 pyproject.toml）
python -m pytest           # 跑全部测试
python -m pytest -k bbs    # 只跑帖子相关的用例
```

`tests/` 下的用例通过 `conftest.py` 的夹具把上传目录、帖子数据与日志文件指向临时目录，不会碰到 `data/` 里的真实数据，可以随时重复运行。

`requirements.txt` 是**全量锁定**：除 Flask、Werkzeug、qrcode 三个直接依赖，也把 Jinja2、MarkupSafe、itsdangerous、click、blinker 的版本一起钉住，换机器不会因为解析出别的版本而出现「我这儿能跑」。升级依赖后请同步回填这几个版本号。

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

三个服务启动项都在 `env` 里写了 `FLASK_PORT` 与 `FLASK_MAX_CONTENT_LENGTH`，所以启动时不会再停下来要求输入端口和上传上限；两个测试启动项不需要这两个变量。

`.vscode/launch.json` 与 `settings.json` 目前是**提交进仓库**的（`git ls-files .vscode` 能看到），方便换机器直接按 F5。若只想本机保留，把它们加进 `.gitignore` 再执行 `git rm -r --cached .vscode` 即可。

