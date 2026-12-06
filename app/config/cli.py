"""启动时的交互式输入：端口与单次上传上限。

只在主进程、且标准输入是终端时调用（是否需要提问由 runtime.py 判断）。
"""

from .defaults import MAX_CONTENT_LENGTH, MAX_PORT, MIN_PORT, PORT


def get_port_from_input(default_port: int = PORT) -> int:
    """询问端口号，输入非法时原地重问，空回车采用默认值。

    Args:
        default_port: 默认端口，调用方保证它在 MIN_PORT..MAX_PORT 之内。

    Returns:
        int: 用户确认或默认的端口号。
    """
    prompt = f"请输入 {MIN_PORT} 到 {MAX_PORT} 之间的端口号（默认 {default_port}）："

    while True:
        user_input = input(prompt).strip()

        if not user_input:
            print(f"✅ 使用默认端口：{default_port}。")
            return default_port

        # isdigit() 顺带挡掉了负数、小数和空串，剩下的只需再查范围
        if user_input.isdigit():
            port = int(user_input)
            if MIN_PORT <= port <= MAX_PORT:
                print(f"✅ 使用端口：{port}。")
                return port
            print(f"❌ 端口必须在 {MIN_PORT} 和 {MAX_PORT} 之间。")
        else:
            print("❌ 输入无效。请输入数字值。")


def get_max_content_length_from_input(
    default_size_bytes: int = MAX_CONTENT_LENGTH,
) -> int:
    """询问单次上传上限，输入单位是 MB，返回字节数。

    Args:
        default_size_bytes: 默认上限（字节），空回车时原样返回。

    Returns:
        int: 用户确认或默认的上限（字节）。
    """
    # 提示里按 MB 展示，实际配置与返回值统一用字节
    default_size_mb = default_size_bytes // (1024 * 1024)
    prompt = f"请输入最大上传大小（MB）（默认 {default_size_mb} MB）："

    while True:
        user_input = input(prompt).strip()

        if not user_input:
            print(f"✅ 使用默认最大上传大小：{default_size_mb} MB。")
            return default_size_bytes

        try:
            max_size_mb = int(user_input)
        except ValueError:
            # 字母、小数、"500MB" 这类带单位的写法都会走到这里
            print("❌ 输入无效。请输入整数值。")
            continue

        if max_size_mb <= 0:
            print("❌ 上传大小必须大于 0 MB。")
            continue

        print(f"✅ 使用最大上传大小：{max_size_mb} MB。")
        return max_size_mb * 1024 * 1024
