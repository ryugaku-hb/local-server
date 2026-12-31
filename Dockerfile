# 运行镜像：Python 3.12 slim + 非 root 用户。
# 构建：docker build -t local-server .
# 运行：docker run -p 5001:5001 -v "$(pwd)/data:/app/data" local-server
# 说明：容器里必须监听 0.0.0.0，否则宿主机转发进来的请求到不了；
# 本项目没有登录鉴权，只把它映射到可信网络（本机或家里的 Wi-Fi）。
FROM python:3.12-slim

# run.py 在交互终端里会询问端口与上传上限，容器里没人应答会卡住：
# 这里直接把两项写进环境变量，_prompt_enabled() 看到后就不再提问。
ENV PYTHONUNBUFFERED=1 \
    FLASK_HOST=0.0.0.0 \
    FLASK_PORT=5001 \
    FLASK_MAX_CONTENT_LENGTH=524288000

WORKDIR /app

# 依赖单独一层：只改业务代码时构建能命中缓存，不必重装
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 非 root 运行；data/ 预建好并交出属主，挂载卷时写入不报权限错误
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 5001

CMD ["python", "run.py"]
