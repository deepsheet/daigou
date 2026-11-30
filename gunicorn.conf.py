import os

# 从环境变量获取端口，默认 8004（与 restart.sh 保持一致）
PORT = int(os.getenv('PORT', '8004'))

# 工作进程数（2核CPU建议2-3个worker）
workers = 3

# 使用 gevent 异步模式（适合 I/O 密集型任务：识图、外部接口调用）
worker_class = 'gevent'

# 每个 worker 的最大并发连接数（3 worker × 50 = 150 条并发上限）
# 可临时放大：DG_WORKER_CONNECTIONS=200 bash restart.sh
worker_connections = int(os.getenv('DG_WORKER_CONNECTIONS', '50'))

# 绑定的地址和端口
bind = f'0.0.0.0:{PORT}'

# 超时时间（外部接口 / 模型调用可能较慢）
timeout = 600

# 访问日志和错误日志
accesslog = 'logs/gunicorn_access.log'
errorlog = 'logs/gunicorn_error.log'
loglevel = 'info'

# 后台运行
daemon = True

# 进程名称
proc_name = 'snapglobal'

# 处理多少请求后回收 worker（防内存泄漏）
# 🔴 识图这类长任务如果跑在 worker 进程内的后台协程里，worker 被回收会腰斩任务；
#    需要长时间连续处理时临时关掉回收（0 = 不回收）：
#   DG_MAX_REQUESTS=0 bash restart.sh
max_requests = int(os.getenv('DG_MAX_REQUESTS', '1000'))
max_requests_jitter = 50 if max_requests else 0

# 不预加载应用（节省内存）
preload_app = False
