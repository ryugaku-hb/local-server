# AGENTS.md — 开发与协作说明

给参与本仓库开发的 AI 助手与协作者的说明。 使用方式、配置项、功能行为等面向使用者的文档见 [README.md](README.md)。

## 目录

- [项目概览](#项目概览)
- [常用命令](#常用命令)
- [代码结构](#代码结构)
- [前端约定](#前端约定)
- [硬性约束](#硬性约束)
- [注释与文档](#注释与文档)
- [测试约定](#测试约定)
- [依赖与数据](#依赖与数据)
- [实现细节备忘](#实现细节备忘)
- [本地调试速查](#本地调试速查)
- [VS Code 启动项](#vs-code-启动项)

## 项目概览

Flask 本地服务器，两个功能模块：文件管理（上传/下载/重命名/删除/预览、搜索筛选、批量打包与删除）与简易 BBS（SQLite 发帖、搜索、置顶）。

默认监听 `127.0.0.1`，**没有账号体系**（可用 `FLASK_AUTH` 临时打开 Basic 认证）。 需要 Python 3.10+（代码使用 `str | None` 写法）。

## 常用命令

```bash
python3 -m venv venv                  # 仅首次
source venv/bin/activate
pip install -r requirements-dev.txt   # 含 pytest + ruff + mypy + pytest-cov；运行依赖见 requirements.txt

python3 run.py            # 启动服务（交互式询问端口与上传上限，回车用默认 5001 / 500 MB）
ruff check .              # 静态检查（规则见 pyproject.toml）
mypy app                  # 类型检查（配置见 pyproject.toml 的 [tool.mypy]）
python -m pytest          # 跑全部测试
python -m pytest -k bbs   # 只跑帖子相关用例
python -m pytest --cov=app --cov-report=term-missing   # 覆盖率，CI 门槛 76%
pre-commit install        # 可选：提交前自动跑 ruff 与基础文件检查
```

推送 `dev` / `main` 或开 PR 时 `.github/workflows/ci.yml` 会在 Python 3.10–3.13 上跑 `ruff check`、`mypy app`、`pytest`（含覆盖率门槛）。

## 代码结构

```text
local-server/
├── run.py                  # 启动入口：取运行时配置 → create_app → app.run
├── requirements.txt        # 运行依赖全量锁定（含传递依赖）
├── requirements-dev.txt    # 开发依赖（pytest + ruff + mypy + pytest-cov）
├── pyproject.toml          # ruff / pytest / mypy / coverage 配置
├── Dockerfile              # python:3.12-slim 镜像，非 root 运行，数据挂在 /app/data
├── .dockerignore           # 镜像构建排除 .git / venv / data / tests
├── .pre-commit-config.yaml # 提交前跑 ruff check 与基础文件检查
│
├── app/
│   ├── __init__.py         # 应用工厂 create_app()：日志配置、蓝图注册、统一错误页
│   ├── security.py         # 请求级防护：Basic 认证、CSRF 来源校验、可信 Host
│   │
│   ├── file/                       # 文件模块
│   │   ├── __init__.py             # 定义 file blueprint
│   │   ├── views.py                # 蓝图定义 + 视图（列表/上传/下载/重命名/删除/预览）
│   │   ├── handlers.py             # 列表页面组装、上传编排与结果汇总、重命名反馈
│   │   ├── file_operations.py      # 保存/下载/删除/重命名/预览/打包的实际操作
│   │   ├── utils.py                # 文件名校验、路径解析、大小格式化、预览类型表
│   │   └── templates/file/         # 文件模块独立模板（含重命名浮层）
│   │
│   ├── bbs/                        # BBS 模块
│   │   ├── __init__.py             # 定义 bbs blueprint
│   │   ├── routes.py               # 蓝图定义 + 视图（/bbs/...）
│   │   ├── handlers.py             # 取参数、调业务、翻成 flash 反馈
│   │   ├── service.py              # 字段校验、长度上限、默认署名、发帖流程
│   │   ├── repository.py           # SQLite 读写、分页与关键词查询、置顶、旧 JSON 导入
│   │   ├── models.py               # Post 数据类（to_dict / from_dict）
│   │   ├── device.py               # 从 UA 认出「设备 · 浏览器 版本」
│   │   ├── static/                 # 模块自带 css / js（含 post_form.js）
│   │   └── templates/bbs/          # 模块模板（含 _icons.html 图标宏）
│   │
│   ├── config/                     # 配置相关
│   │   ├── __init__.py             # 对外导出 Config 与 get_runtime_config
│   │   ├── config.py               # 配置类 + 启动前校验 Config.validate()
│   │   ├── defaults.py             # 各项默认值（可被环境变量覆盖）
│   │   ├── runtime.py              # 主/子进程分别取运行时配置
│   │   └── cli.py                  # 交互式输入端口与上传大小限制
│   │
│   ├── utils.py                    # 公共小工具（容量格式化等）
│   ├── lan.py                      # 局域网地址识别（顶栏访问地址提示用）
│   ├── qr.py                       # 局域网地址二维码（/qr/lan.svg，本地生成）
│   ├── static/                     # 公共静态资源，base.html 统一引入
│   │   ├── favicon.svg             # 站点图标（内联 SVG，不额外发请求依赖）
│   │   ├── vendor/pico.min.css     # Pico.css（v2.1.1，MIT，本地副本）
│   │   ├── css/                    # app.css（主题与组件）、flash-messages.css、motion.css（动效）
│   │   └── js/                     # flash（提示）、upload-form（上传）、panel-toggle（面板开合）、
│   │                               # file-list（局部刷新）、file-name-scroll（长名滚动）、scroll-memory（记滚动位）、
│   │                               # file-preview（图片/视频/PDF/文本全屏预览）、file-rename（重命名浮层）、
│   │                               # theme（浅色/深色切换）
│   └── templates/                  # 公共模板（base.html、error.html、flash 消息片段）
│
├── data/                   # 运行时数据（已 ignore；备份只需拷它）
│   ├── uploads/            # 用户上传的文件（不可再生）
│   ├── bbs/posts.db        # 帖子数据库（SQLite）
│   └── logs/app.log        # 运行日志（可再生，1 MB 滚动保留 3 份）
│
├── .github/workflows/      # CI（ruff + mypy + pytest 矩阵）
├── .github/dependabot.yml  # pip 与 GitHub Actions 的每周依赖更新
└── tests/                  # pytest 用例，与源码镜像：file/ bbs/ config/；跨模块用例在根下
```

分层约定：视图只做参数与响应，编排放 `handlers.py`，业务规则放 `service.py` / `file_operations.py`，持久化只走 `repository.py`。 新增功能按现有模块落位，不跨层直接读写。

## 前端约定

样式使用 [Pico.css](https://picocss.com) v2.1.1（MIT），文件在 `app/static/vendor/pico.min.css`，由 `base.html` 本地引用——**不依赖 CDN，断网也能正常显示**。

Pico 是语义化框架：写 `<h1>`、`<form>`、`<table>`、`<button>` 就自动有样式，不需要记类名。 项目在它之上加了自己的主题与组件样式，各文件职责：

- `app/static/css/app.css`：主题变量（靛蓝主色、深浅两套色板、卡片/描边/阴影）、顶栏与访问地址条、卡片与可折叠面板、上传投放区、文件表格、重命名与预览浮层、按钮与错误页

- `app/static/css/motion.css`：入场、局部替换、按钮反馈等纯 CSS 动效

- `app/static/css/flash-messages.css`：右下角浮层提示的外观与进度条

- `app/static/js/flash-messages.js`：浮层提示的服务端消息接管、自动消失与关闭

- `app/static/js/upload-form.js`：上传框的拖放、粘贴截图、多选清单、逐个移除与超限预检

- `app/static/js/panel-toggle.js`：上传卡与发帖卡的收起/展开，状态记在 sessionStorage

- `app/static/js/file-list.js`：删除文件的局部刷新（失败回退整页）

- `app/static/js/file-name-scroll.js`：桌面长文件名悬停横向滚动（手机端折行）

- `app/static/js/scroll-memory.js`：文件 / 留言板来回切换时记住滚动位置

- `app/static/js/file-preview.js`：图片、视频、PDF 与纯文本的全屏预览浮层（左右切换、键盘、手机滑动）

- `app/static/js/file-rename.js`：重命名浮层的打开与目标地址填充

- `app/static/js/theme.js`：浅色 / 深色切换，选择存 localStorage，没选过时跟随系统

- `app/static/js/lan-qr.js`：地址条二维码按钮与原生 `dialog` 浮层的打开/关闭

- `app/bbs/static/css/styles.css`：留言板的写帖区、搜索栏、按天分组的时间线、置顶、分页与正文折叠

- `app/bbs/static/js/post_form.js`：发帖的局部提交、校验提示、长文折叠与署名记忆

改主题色只需动 `app.css` 顶部的 `--pico-primary` 几行，全站按钮、链接、高亮会一起变。 **新增颜色不要写死字面值**：先在 `:root:not([data-theme="dark"])` 与 `[data-theme="dark"]` 两个变量块里成对加一个 `--app-*` 变量，组件只引用变量，否则深色主题下会出现刺眼的浅色块。 例外只有二维码白底、预览遮罩与其上的白字、PDF/文本 iframe 的白底。 **没有构建步骤**，改完刷新即可；但 Flask 会缓存已编译模板，改了模板要重启进程。 前端扩展名白名单与后端 `ALLOWED_EXTENSIONS` 同源，由模板写进 `data-allowed`，不要在前端硬编码另一份。 升级 Pico 只替换 `vendor/pico.min.css` 一个文件。

## 硬性约束

- **路径校验**：所有涉及上传目录的路径拼接必须走 `app/file/utils.py` 的 `resolve_upload_path()`。 它先拒绝空名、绝对路径和含 `..` / `/` / `\` 的名字，再对拼接结果做目录归属校验，最后用 `realpath` 解析软链后再比一次，确认没有跳出上传目录。 **新增文件操作时复用它，不要自己拼路径。**

- **上传白名单**：`ALLOWED_EXTENSIONS`（`app/config/defaults.py`）只允许常见文档、图片、视频、压缩包等扩展名，改这里即可扩大或收紧范围。 重命名同样走这份白名单，不会改名成无法下载的类型。

- **预览白名单**：`PREVIEW_TYPES`（`app/file/utils.py`）只放行图片、PDF、MP4/MOV，以及按 `text/plain` 输出的 `txt` / `md`；所有内联响应带 `X-Content-Type-Options: nosniff`，文本超过 2 MB 直接 415。 SVG、HTML 一律不内联，防止上传内容被当成页面脚本执行。 其它类型 `/file/view/<文件名>` 返回 415。

- **请求防护**：`app/security.py` 在 `before_request` 里统一做三件事——设置了 `FLASK_AUTH` 时校验 HTTP Basic（用 `hmac.compare_digest` 比较）、改写类请求的 `Origin` / `Referer` 必须是本站、`Host` 头必须在 `TRUSTED_HOSTS` 里（监听 `0.0.0.0` 时自动带上默认路由 IP）。 新增入口不要绕过这三个钩子，也不要自己再写一套来源校验。

- **无账号体系**：默认没有任何身份与权限校验，放开局域网监听后任何人都能上传、下载、删除全部文件与帖子，也能删除、置顶任意帖子。 别假设存在用户身份；需要时用户得自己设 `FLASK_AUTH` 或挂反向代理。

- **调试模式不外放**：`Config.validate()` 会拒绝 `FLASK_DEBUG=true` 且 `FLASK_HOST` 非 `127.0.0.1` / `localhost` 的组合并在启动时报错退出，不要绕过这个校验。 `FLASK_AUTH` 不含冒号同样会被拒。

## 注释与文档

docstring 统一用 **Google 风格**（`Args` / `Returns` / `Raises` / `Examples`），中文句子以「。」收尾；类型写在注解里，不在 docstring 里重复。`ruff check .` 现在会跑 `D` 组规则（`convention = "google"`，忽略只针对英文标点的 `D415`），docstring 缺失或格式不对会直接失败。

- 模块、类、函数（含 `_` 开头的私有函数与视图）都要有 docstring：一句话说清「做什么」，实现细节留给代码

- 多参数或返回值不直观的函数补 `Args` / `Returns`；两三行的小函数一句 summary 即可

- docstring 里出现反斜杠（如 `..`、`\`）时用 `r"""`，避免被当成转义

- `data/` 不参与 lint：里面可能有用户上传的 `.py`

### Markdown 排版

README 与 AGENTS.md 都按同一套规则写，避免编辑器格式化把版式改乱：

- 表格用紧凑写法：`| a | b |` 配 `| --- | --- |`，不靠补空格对齐列宽；表格上方加 `<!-- prettier-ignore -->`，否则 Prettier 会重新对齐、把列宽撑开

- 列表用松散写法：列表项之间空一行，嵌套列表同理，Prettier 会保留这个空行；只作索引用的列表（如 README 目录）例外，保持紧凑

- `。` `？` `！` 后接内容时留一个空格；`**加粗**` 与 `[链接](url)` 紧邻正文时两侧也各留一个空格，不要贴在汉字上

- 需要强调的风险与前提用 GitHub Alerts（`> [!NOTE]`、`[!TIP]`、`[!IMPORTANT]`、`[!WARNING]`、`[!CAUTION]`），不要只用加粗或「注意：」开头；类型名必须大写且单独成行

- 标题只用一至三级：四级及以下的细分小节写成 `▋ **标题名**`，不出现 `####`、`#####`、`######`。 这类伪标题同时用在「功能一览」这类分段处（如 `▋ **文件**`），与真正的 `###` 标题在视觉上区分开

## 测试约定

`tests/` 与源码镜像：`tests/file/`、`tests/bbs/`、`tests/config/`，跨模块的错误页与全局夹具放在 `tests/` 根下（`conftest.py`、`test_error_pages.py`、`test_security.py`、`test_lan.py`、`test_qr.py`）。

`conftest.py` 的夹具把上传目录、帖子数据与日志文件指向临时目录，并清空 `AUTH` / `TRUSTED_HOSTS`，不会碰 `data/` 里的真实数据，也不会被开发机上的环境变量影响，可随时重复运行。 路径守卫、扩展名白名单、重命名、纯文本预览、帖子 ID 与删除/搜索/置顶、错误页与日志落盘、请求防护都已有覆盖；**新增功能先补用例**，改动时能被立即发现。

CI 会跑覆盖率门槛（当前 82%，门槛 76%），大面积未测试的新代码会直接让流水线失败。 `.github/workflows/ci.yml` 拆成 ruff / mypy / test 三个 job，test 跑 Python 3.10–3.13 矩阵。

## 依赖与数据

- `requirements.txt` 是 **全量锁定**：除 Flask、Werkzeug、qrcode 三个直接依赖，也钉住 Jinja2、MarkupSafe、itsdangerous、click、blinker 的版本。 升级依赖后同步回填这几个版本号。

- `requirements-dev.txt` 里的 `coverage` **必须钉 7.16.0**：7.17 起要求 Python ≥ 3.11，会装不进 CI 的 3.10 矩阵。

- 运行时数据都在项目根的 `data/`，已 ignore，**不要提交**，也不要在代码里写死别的路径：默认路径锚定项目根，可用 `UPLOAD_FOLDER` / `BBS_DB_FILE` / `LOG_FILE` 覆盖。

- 413（请求体超限）与 500（未处理异常）写入 `data/logs/app.log`，格式 `时间 级别 模块: 消息`；404 只返回错误页、不记日志，避免被扫描器刷满。 单个日志文件 1 MB，滚满后依次存成 `app.log.1`、`app.log.2`、`app.log.3`。

- 帖子存在 `data/bbs/posts.db`（SQLite 单文件），发帖、删帖都是单行事务。 不停服务也能拿一致快照：`sqlite3 data/bbs/posts.db ".backup data/bbs/posts.backup.db"`。

- 旧数据兼容：首次启动时若库里没有帖子、而 `data/bbs/posts.json` 存在，会自动导入全部记录并把原文件改名为 `posts.json.migrated-<时间戳>` 留档（不删除）。 帖子表结构变更同样在启动时用 `ALTER TABLE` 自动补列（如 `device`、`pinned`），保持无需手工迁移的惯例。

- `.github/dependabot.yml` 每周提 pip 与 GitHub Actions 的升级 PR；合并前先本地跑一遍 `ruff check . && mypy app && python -m pytest`。

## 实现细节备忘

README 只讲用户能看到的行为，这些是背后的约束，改动相关代码时容易踩到：

- **预览响应**：视频走 Range 响应，浏览器才能拖进度条；`txt` / `md` 以 `text/plain` + `X-Content-Type-Options: nosniff` 内联，超过 2 MB 直接 415；SVG、HTML 一律不内联。

- **批量打包**：`build_zip_archive()` 先逐个校验文件名与存在性，任何一个缺失就整体拒绝，避免下发残缺压缩包；归档超过 32 MB 会滚到 `SpooledTemporaryFile`，不把整个上传目录读进内存；单次上限 200 个。

- **同名上传**：用 `O_CREAT | O_EXCL` 原子抢占文件名，两个同名上传同时到达时内核只让一个成功，不会有「先查再写」的竞态。

- **目录扫描**：列表用 `scandir` 一次拿到类型与大小，结果按目录 `mtime` 缓存在模块级字典里，上传/删除/改名都会让缓存自然失效。

- **来源校验**：改写类请求（非 `GET` / `HEAD` / `OPTIONS` / `TRACE`）的 `Origin` / `Referer` 必须指向本站，否则 403。 两个头都缺失时放行，所以 `curl` 与脚本不受影响，而浏览器发起的跨站表单一定会带 `Origin`；反向代理若改写或丢弃这两个头，需要让它原样透传。

- **Host 白名单**：`Host` 头必须在回环地址、当前局域网 IP 或 `FLASK_TRUSTED_HOSTS` 列出的名字里，用来挡 DNS rebinding。 推导逻辑在 `build_trusted_hosts()`，监听 `0.0.0.0` 时自动带上默认路由 IP；用域名或反向代理访问时把域名写进该变量。

- **环境与构建**：装了 Docker 可以直接跑镜像（数据挂载到 `/app/data`）：

```bash
docker build -t local-server .
docker run --rm -p 5001:5001 -v "$PWD/data:/app/data" local-server
```

## 本地调试速查

- 改了模板不生效：Flask 会缓存已编译模板，重启进程；只改 CSS / JS 刷新页面即可。

- 重启后提示消失或每次都要重新输入认证：没固定 `FLASK_SECRET_KEY`，设一个固定值。

- 想确认错误原因：看 `data/logs/app.log`，413 与 500 都有记录（404 不记）。

- 调试模式不能对外：`Config.validate()` 会拒绝 `FLASK_DEBUG=true` 且 `FLASK_HOST` 非回环的组合，因为 Werkzeug 调试器能查看源码与调用栈，暴露到局域网等于把服务器交出去。

## VS Code 启动项

`.vscode/launch.json` 预置五个启动项（Run and Debug `⌘⇧D` 或 `F5`）：

<!-- prettier-ignore -->
| 启动项 | 用途 |
| --- | --- |
| 启动服务（调试） | 日常调试。关闭热重载，断点稳定 |
| 启动服务（热重载） | 改代码自动重启，适合调模板与样式 |
| 启动服务（局域网可访问） | 监听 `0.0.0.0`，供手机或其它电脑访问 |
| 运行全部测试 | 跑 `tests/` 全部用例，可在断点处查看变量 |
| 调试当前测试文件 | 只跑当前打开的那个测试文件 |

三个服务启动项在 `env` 里写了 `FLASK_PORT` 与 `FLASK_MAX_CONTENT_LENGTH`，启动时不会再停下来要求输入；两个测试启动项不需要这两个变量。

`.vscode/launch.json` 与 `settings.json` 目前 **提交进仓库**（`git ls-files .vscode` 可见），方便换机器直接按 F5。
