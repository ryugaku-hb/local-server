from .defaults import MAX_CONTENT_LENGTH, MAX_PORT, MIN_PORT, PORT


def get_port_from_input(default_port: int = PORT) -> int:
    """提示用户输入端口号，验证输入是否为有效的整数且在有效范围内。

    端口范围说明：
    - 低于 1024 的端口通常需要管理员权限（特权端口），不适合普通应用。
    - 65535 是 TCP/UDP 端口的最大值。

    Args:
        default_port (int): 默认端口号，当用户不输入或输入无效时使用。应在有效范围内。

    Returns:
        int: 最终使用的端口号。
    """
    # 构建用户提示信息
    prompt = (
        f"请输入 {MIN_PORT} 到 {MAX_PORT} 之间的端口号 "
        f"（默认 {default_port}）："
    )  # 隐式字符串拼接: 两个或多个相邻的字符串字面量，会在编译期自动拼接

    while True:
        # 获取用户输入并去除首尾空白
        user_input = input(prompt).strip()

        # 如果用户直接回车，使用默认端口
        if not user_input:
            print(f"✅ 使用默认端口：{default_port}。")
            return default_port

        # 检查输入是否为纯数字
        if user_input.isdigit():
            port = int(user_input)

            # 验证端口范围
            if MIN_PORT <= port <= MAX_PORT:
                print(f"✅ 使用端口：{port}。")
                return port
            else:
                print(f"❌ 端口必须在 {MIN_PORT} 和 {MAX_PORT} 之间。")
        else:
            print("❌ 输入无效。请请输入数字值。")


def get_max_content_length_from_input(
    default_size_bytes: int = MAX_CONTENT_LENGTH,
) -> int:
    """提示用户输入最大上传文件大小，并验证输入是否为有效的整数。

    单位说明：
    - 输入单位为兆字节 MB
    - 实际返回值单位为字节 bytes

    Args:
        default_size_bytes (int):
            默认最大上传大小（字节），当用户不输入或输入无效时使用。

    Returns:
        int: 最终使用的最大请求体大小（字节）。
    """
    # 将默认值从 bytes 转换为 MB，仅用于在提示信息中显示给用户
    default_size_mb = default_size_bytes // (1024 * 1024)

    # 构建用户提示信息
    # 使用相邻 f-string 自动拼接，使长字符串更易读
    prompt = (
        f"请输入最大上传大小（MB）"
        f"（默认 {default_size_mb} MB）："
    )

    while True:
        # 获取用户输入并去除首尾空白
        user_input = input(prompt).strip()

        # 如果用户直接回车（空输入），使用默认大小
        if not user_input:
            print(f"✅ 使用默认最大上传大小：{default_size_mb} MB。")
            return default_size_bytes

        # 用户输入了内容，尝试将其解析为整数
        try:
            max_size_mb = int(user_input)
        except ValueError:
            # 输入无法转换为整数（如字母、小数等）
            print("❌ 输入无效。请请输入整数值。")
            continue  # 回到循环开头，重新提示用户输入

        # 输入是整数，但不在有效范围内
        if max_size_mb <= 0:
            print("❌ 上传大小必须大于 0 MB。")
            continue

        max_size_bytes = max_size_mb * 1024 * 1024
        print(f"✅ 使用最大上传大小：{max_size_mb} MB。")
        return max_size_bytes
