#!/bin/bash

# 🟢 SnapGlobal 启动/重启脚本 - Gunicorn + Gevent（多进程并发）
# 本地开发和服务端生产共用；deploy.sh 部署到服务器后会远程调用本脚本

# 设置环境变量（生产环境）
export PORT=8004
export FLASK_ENV=production
export FLASK_DEBUG=0

# 🟡 长任务（识图、外部接口调用）跑在 worker 进程内的后台协程里，
#    worker 因 max_requests 回收时会被腰斩。平时保留 1000 防内存泄漏；
#    压测 / 批量处理时关掉回收：
#      DG_MAX_REQUESTS=0 DG_WORKER_CONNECTIONS=200 bash restart.sh
#    不带变量正常重启就回到下面的默认值。改这些值必须重跑本脚本才生效
#    （SIGHUP 不会改已跑进程的环境变量）。
export DG_MAX_REQUESTS="${DG_MAX_REQUESTS:-1000}"
export DG_WORKER_CONNECTIONS="${DG_WORKER_CONNECTIONS:-50}"

APP_NAME="SnapGlobal"
ENTRY="src.web_server:app"

# gunicorn.conf.py 里的 logs/ 是相对路径，不先站对目录会把日志写到别处
cd "$(dirname "$0")" || exit 1

# 确保日志目录存在
mkdir -p logs

# 🔴 服务器系统 python3 只有 3.6，跑不了 Flask 2.3（要求 >=3.8），
#    项目自带 venv 时必须先激活：既拿到 3.9 解释器，也拿到 venv 里的 gunicorn。
#    本地开发没有 venv 时自动跳过，继续用系统 gunicorn。
if [ -f "venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source venv/bin/activate
fi

# 🔴 多 worker 必须共享同一个 SECRET_KEY：未显式设置时从 userdata/secret_key 读取，
#    文件不存在则生成一次（userdata/ 不参与部署同步，线上会自动生成自己的密钥）。
if [ -z "$SECRET_KEY" ]; then
    mkdir -p userdata
    if [ ! -s userdata/secret_key ]; then
        python3 -c "import secrets; print(secrets.token_hex(32))" > userdata/secret_key
        chmod 600 userdata/secret_key
    fi
    export SECRET_KEY="$(cat userdata/secret_key)"
fi

# 入口文件缺失时直接给结论，别让一屏 gunicorn 报错把人引去猜
if [ ! -f "src/web_server.py" ] || [ ! -f "gunicorn.conf.py" ]; then
    echo "❌ 缺少启动入口：需要 src/web_server.py（暴露 Flask app 变量）和 gunicorn.conf.py"
    echo "   当前目录: $(pwd)"
    exit 1
fi

if ! command -v gunicorn > /dev/null 2>&1; then
    echo "❌ 未找到 gunicorn，请先安装依赖（pip install -r requirements.txt）"
    exit 1
fi

# 先关闭已存在的服务
echo "正在检查并关闭已存在的服务..."

# 🔴 只停 SnapGlobal 自己的 gunicorn master，两个真实的坑：
# 1) 同一台服务器上可能还跑着别的 gunicorn 站点（例如 8008 / 8009），它们的启动命令
#    同样是 `gunicorn ... src.web_server:app`。用 pkill -f "src.web_server" 会把它们
#    一起误杀，而那些服务只配了 @reboot 自启，杀掉之后必须人工恢复。
# 2) 别用 kill -9 $(lsof -ti:${PORT}) 连 worker 一起硬杀，正在跑的长请求会被腰斩。
# 定位 master：监听 ${PORT} 且父进程为 1 的那个（worker 的父进程是 master）。
# 给 master 发 TERM，gunicorn 会自己优雅收掉全部 worker。
MASTER=""
# -sTCP:LISTEN 只认监听者：不加它会把浏览器连到 ${PORT} 的 CLOSE_WAIT 连接
# 也当成候选，既拖慢判断，也会在「端口是否被占用」上看错
for p in $(lsof -t -i:${PORT} -sTCP:LISTEN 2>/dev/null); do
    [ "$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')" = "1" ] && MASTER="$p"
done

if [ -n "$MASTER" ]; then
    echo "SnapGlobal gunicorn master PID: $MASTER，正在优雅停止..."
    kill -TERM "$MASTER"
    for i in $(seq 1 15); do
        kill -0 "$MASTER" 2>/dev/null || break
        sleep 1
    done
    if kill -0 "$MASTER" 2>/dev/null; then
        echo "15 秒还没退净（可能有请求卡在长超时），强制清理..."
        kill -9 "$MASTER" 2>/dev/null
        kill -9 $(lsof -t -i:${PORT} -sTCP:LISTEN 2>/dev/null) 2>/dev/null
    fi
    echo "已停止"
else
    echo "${PORT} 端口未被占用，无需停止"
fi

# 🔴 不要用 pkill -f "src/web_server.py"：同机其它项目可能用同样的入口名跑着
#    开发服务器，会被一起误杀。端口上的 master 已经在上面处理干净了。

echo "已完成端口清理"

# 启动服务 - 使用 Gunicorn + Gevent（多进程异步模式）
echo "Python: $(python3 -V 2>&1) / gunicorn: $(command -v gunicorn)"
echo "正在启动 ${APP_NAME} 服务（PORT=${PORT} max_requests=${DG_MAX_REQUESTS} worker_connections=${DG_WORKER_CONNECTIONS}），详细日志请查看 logs/gunicorn_error.log ..."
# gunicorn.conf.py 里 daemon=True，会自己 fork 到后台，SSH 断开不受影响
gunicorn -c gunicorn.conf.py "$ENTRY"

# 等待服务启动（最多 20 秒，每 2 秒探一次；gunicorn + gevent 冷启动可能超过 3 秒）
echo "等待服务就绪..."
OK=0
for i in $(seq 1 10); do
    # 🔴 用 127.0.0.1 而不是 localhost：部分机器 localhost 先解析到 IPv6 ::1，会误报启动失败
    # 🔴 必须判 HTTP 状态码：curl -s 对 404 也返回退出码 0，只看退出码会把挂着的服务报成成功
    CODE=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://127.0.0.1:${PORT}/api/health")
    if [ "$CODE" = "200" ]; then
        OK=1
        break
    fi
    sleep 2
done

# 检查服务是否成功启动
if [ "$OK" = "1" ]; then
    echo "服务启动成功！"
    echo "服务运行在 http://localhost:${PORT}"

    # 只在本地桌面环境打开浏览器，服务器上静默跳过，避免 xdg-open 噪音
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open "http://localhost:${PORT}" > /dev/null 2>&1 || true
    fi
else
    echo "服务启动失败，请检查日志文件 logs/gunicorn_error.log"
    echo "最后 20 行日志："
    tail -n 20 logs/gunicorn_error.log
    exit 1
fi

echo ""
echo "可以通过以下命令检查服务状态："
echo "curl http://127.0.0.1:${PORT}/api/health"
