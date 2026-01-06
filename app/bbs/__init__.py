"""
BBS 模块蓝图初始化

此模块定义了 BBS（公告板系统）的 Flask Blueprint，包括：
- Blueprint 创建和配置
- 路由注册
- 模板和静态文件目录设置

Blueprint 名称: bbs
URL 前缀: /bbs
模板目录: templates/
静态文件目录: static/
"""

from flask import Blueprint

# 创建 BBS 模块的 Blueprint
# - 名称: "bbs"，用于 url_for() 引用
# - URL 前缀: "/bbs"，所有路由以 /bbs 开头
# - 模板文件夹: "templates"，相对于此模块
# - 静态文件夹: "static"，相对于此模块
bbs_bp = Blueprint(
    "bbs",
    __name__,
    url_prefix="/bbs",
    template_folder="templates",
    static_folder="static",
)

# --- Blueprint 参数详细说明 ---

# 实例: bbs_bp
# 定义的 Blueprint 实例，后续用它来注册路由。
# 例如: @bbs_bp.route("/")

# 参数: "bbs"
# 创建一个名为 "bbs" 的 Blueprint，"bbs" 是 Blueprint 的名称，也是 url_for() 和 endpoint 的前缀。
# 例如: url_for("bbs.index") 就是访问这个模块的 index 视图。

# 参数: __name__
# 当前模块的名字。
# Flask 用它来定位模板和静态文件目录的相对路径。

# 参数: url_prefix="/bbs"
# 这个模块所有的路由都会以 /bbs 开头。
# Blueprint 路由: @bbs_bp.route("/"), 实际访问路径: /bbs/。
# Blueprint 路由: @bbs_bp.route("/new"), 实际访问路径: /bbs/new。

# 参数: template_folder="templates"
# 告诉 Flask: 这个 Blueprint 使用相对路径 "templates" 作为模板目录。
# 路径是相对于定义这个 Blueprint 的 Python 文件。

# 参数: static_folder="static"
# 类似 template_folder，但用于静态文件 (CSS, JS, 图片等)。
# 访问静态文件: url_for("bbs.static", filename="style.css") -> /bbs/static/style.css

# 导入路由模块，注册所有路由
from . import routes  # noqa: F401
