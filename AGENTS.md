# AGENTS.md — 开发与协作说明

给参与本仓库开发的 AI 助手与协作者的说明。使用方式、配置项、功能行为等面向使用者的文档见 [README.md](README.md)。

## 项目概览

Flask 本地服务器，两个功能模块：文件管理（上传/下载/删除/预览、搜索筛选、批量打包与删除）与简易 BBS（SQLite 发帖）。
默认监听 `127.0.0.1`，**没有登录与鉴权**。需要 Python 3.10+（代码使用 `str | None` 写法）。

## 常用命令

```bash
python3 -m venv venv                  # 仅首次
source venv/bin/activate
pip install -r requirements-dev.txt   # 含 pytest + ruff；运行依赖见 requirements.txt

python3 run.py            # 启动服务（交互式询问端口与上传上限，回车用默认 5001 / 500 MB）
ruff check .              # 静态检查（规则见 pyproject.toml）
python -m pytest          # 跑全部测试
python -m pytest -k bbs   # 只跑帖子相关用例
```

推送 `dev` / `main` 或开 PR 时 `.github/workflows/ci.yml` 会自动跑 `ruff check` 与 `pytest`。

## 代码结构

```text
local-server/
├── run.py                  # 启动入口：取运行时配置 → create_app → app.run
├── requirements.txt        # 运行依赖全量锁定（含传递依赖）
├── requirements-dev.txt    # 开发依赖（pytest + ruff）
├── pyproject.toml          # ruff 规则与 pytest 配置（testpaths / pythonpath）
│
├── app/
│   ├── __init__.py         # 应用工厂 create_app()：日志配置、蓝图注册、404/413/500 错误页
│   │
│   ├── file/                       # 文件模块
│   │   ├── __init__.py             # 定义 file blueprint
│   │   ├── views.py                # 蓝图定义 + 视图（列表/上传/下载/删除/预览）
│   │   ├── handlers.py             # 列表页面组装、上传编排与结果汇总
│   │   ├── file_operations.py      # 保存/下载/删除/预览的实际操作
│   │   ├── utils.py                # 文件名校验、路径解析、大小格式化、预览类型表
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
│   │   ├── config.py               # 配置类 + 启动前校验 Config.validate()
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
├── data/                   # 运行时数据（已 ignore；备份只需拷它）
│   ├── uploads/            # 用户上传的文件（不可再生）
│   ├── bbs/posts.db        # 帖子数据库（SQLite）
│   └── logs/app.log        # 运行日志（可再生，1 MB 滚动保留 3 份）
│
├── .github/workflows/      # CI（ruff + pytest）
└── tests/                  # pytest 用例，与源码镜像：file/ bbs/ config/；跨模块用例在根下
```

分层约定：视图只做参数与响应，编排放 `handlers.py`，业务规则放 `service.py` / `file_operations.py`，持久化只走 `repository.py`。新增功能按现有模块落位，不跨层直接读写。

## 前端约定

样式使用 [Pico.css](https://picocss.com) v2.1.1（MIT），文件在 `app/static/vendor/pico.min.css`，由 `base.html` 本地引用——**不依赖 CDN，断网也能正常显示**。

Pico 是语义化框架：写 `<h1>`、`<form>`、`<table>`、`<button>` 就自动有样式，不需要记类名。项目在它之上加了自己的主题与组件样式，各文件职责：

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

改主题色只需动 `app.css` 顶部的 `--pico-primary` 几行，全站按钮、链接、高亮会一起变。**没有构建步骤**，改完刷新即可；但 Flask 会缓存已编译模板，改了模板要重启进程。前端扩展名白名单与后端 `ALLOWED_EXTENSIONS` 同源，由模板写进 `data-allowed`，不要在前端硬编码另一份。升级 Pico 只替换 `vendor/pico.min.css` 一个文件。

## 硬性约束

- **路径校验**：所有涉及上传目录的路径拼接必须走 `app/file/utils.py` 的 `resolve_upload_path()`。它先拒绝空名、绝对路径和含 `..` / `/` / `\` 的名字，再对拼接结果做目录归属校验，确认没有跳出上传目录。**新增文件操作时复用它，不要自己拼路径。**
- **上传白名单**：`ALLOWED_EXTENSIONS`（`app/config/defaults.py`）只允许常见文档、图片、视频、压缩包等扩展名，改这里即可扩大或收紧范围。
- **预览白名单**：`PREVIEW_TYPES`（`app/file/utils.py`）只放行图片、PDF 与 MP4/MOV，内联响应带 `X-Content-Type-Options: nosniff`；SVG、HTML、文本一律不内联，防止上传内容被当成页面脚本执行。其它类型 `/file/view/<文件名>` 返回 415。
- **无鉴权**：本项目没有登录与鉴权，放开局域网监听后任何人都能上传、下载、删除全部文件与帖子。不要假设存在用户身份或权限校验。
- **调试模式不外放**：`Config.validate()` 会拒绝 `FLASK_DEBUG=true` 且 `FLASK_HOST` 非 `127.0.0.1` / `localhost` 的组合并在启动时报错退出，不要绕过这个校验。

## 注释与文档

docstring 统一用 **Google 风格**（`Args` / `Returns` / `Raises` / `Examples`），中文句子以「。」收尾；类型写在注解里，不在 docstring 里重复。`ruff check .` 现在会跑 `D` 组规则（`convention = "google"`，忽略只针对英文标点的 `D415`），docstring 缺失或格式不对会直接失败。

- 模块、类、函数（含 `_` 开头的私有函数与视图）都要有 docstring：一句话说清「做什么」，实现细节留给代码
- 多参数或返回值不直观的函数补 `Args` / `Returns`；两三行的小函数一句 summary 即可
- docstring 里出现反斜杠（如 `..`、`\`）时用 `r"""`，避免被当成转义
- `data/` 不参与 lint：里面可能有用户上传的 `.py`

## 测试约定

`tests/` 与源码镜像：`tests/file/`、`tests/bbs/`、`tests/config/`，跨模块的错误页与全局夹具放在 `tests/` 根下（`conftest.py`、`test_error_pages.py`、`test_lan.py`、`test_qr.py`）。

`conftest.py` 的夹具把上传目录、帖子数据与日志文件指向临时目录，不会碰 `data/` 里的真实数据，可随时重复运行。路径守卫、扩展名白名单、帖子 ID 与删除逻辑、错误页与日志落盘都已有覆盖；**新增功能先补用例**，改动时能被立即发现。

## 依赖与数据

- `requirements.txt` 是**全量锁定**：除 Flask、Werkzeug、qrcode 三个直接依赖，也钉住 Jinja2、MarkupSafe、itsdangerous、click、blinker 的版本。升级依赖后同步回填这几个版本号。
- 运行时数据都在项目根的 `data/`，已 ignore，**不要提交**，也不要在代码里写死别的路径：默认路径锚定项目根，可用 `UPLOAD_FOLDER` / `BBS_DB_FILE` / `LOG_FILE` 覆盖。
- 413（请求体超限）与 500（未处理异常）写入 `data/logs/app.log`，格式 `时间 级别 模块: 消息`；404 只返回错误页、不记日志，避免被扫描器刷满。
- 帖子表结构变更在启动时用 `ALTER TABLE` 自动补列（如 `device`），保持无需手工迁移的惯例。

## VS Code 启动项

`.vscode/launch.json` 预置五个启动项（Run and Debug `⌘⇧D` 或 `F5`）：

| 启动项 | 用途 |
| --- | --- |
| 启动服务（调试） | 日常调试。关闭热重载，断点稳定 |
| 启动服务（热重载） | 改代码自动重启，适合调模板与样式 |
| 启动服务（局域网可访问） | 监听 `0.0.0.0`，供手机或其它电脑访问 |
| 运行全部测试 | 跑 `tests/` 全部用例，可在断点处查看变量 |
| 调试当前测试文件 | 只跑当前打开的那个测试文件 |

三个服务启动项在 `env` 里写了 `FLASK_PORT` 与 `FLASK_MAX_CONTENT_LENGTH`，启动时不会再停下来要求输入；两个测试启动项不需要这两个变量。

`.vscode/launch.json` 与 `settings.json` 目前**提交进仓库**（`git ls-files .vscode` 可见），方便换机器直接按 F5。
