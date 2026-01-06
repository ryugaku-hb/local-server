"""
文件模块蓝图初始化

此模块定义了文件上传/下载功能的 Flask Blueprint，包括：
- Blueprint 创建和配置
- 路由注册
- 模板和静态文件目录设置

Blueprint 名称: file
URL 前缀: /file
模板目录: templates/
静态文件目录: static/
"""

from flask import Blueprint

# 创建文件模块的 Blueprint
# - 名称: "file"，用于 url_for() 引用
# - URL 前缀: "/file"，所有路由以 /file 开头
# - 模板文件夹: "templates"，相对于此模块
# - 静态文件夹: "static"，相对于此模块
file_bp = Blueprint(
    "file",
    __name__,
    url_prefix="/file",
    template_folder="templates",
    static_folder="static",
)

# --- Blueprint 参数详细说明 ---

# 实例: file_bp
# 定义的 Blueprint 实例，后续用它来注册路由。
# 例如: @file_bp.route("/upload")

# 参数: "file"
# 创建一个名为 "file" 的 Blueprint，"file" 是 Blueprint 的名称，也是 url_for() 和 endpoint 的前缀。
# 例如: url_for("file.index") 就是访问这个模块的 index 视图。
# 如果是 "bbs" 模块，就写 Blueprint("bbs", ...)，然后访问: url_for("bbs.index")。

# 参数: __name__
# 当前模块的名字。
# Flask 用它来定位模板和静态文件目录的相对路径。

# 参数: url_prefix="/file"
# 这个模块所有的路由都会以 /file 开头。
# Blueprint 路由: @file_bp.route("/"), 实际访问路径: /file/。
# Blueprint 路由: @file_bp.route("/upload"), 实际访问路径: /file/upload。
# 避免多个模块路由冲突 (每个模块有独立命名空间)。

# 参数: template_folder="templates"
# 告诉 Flask: 这个 Blueprint 使用相对路径 "templates" 作为模板目录。
# 路径是相对于定义这个 Blueprint 的 Python 文件。

# 参数: static_folder="static"
# 类似 template_folder，但用于静态文件 (CSS, JS, 图片等)。
# 访问静态文件: url_for("file.static", filename="style.css") -> /file/static/style.css

# 导入路由模块，注册所有路由
from . import routes  # noqa: F401
