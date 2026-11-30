# SnapGlobal 拍照跨境代购

> 拍一张照片，找到中国的同款好价。

面向海外用户的「以图找货」导购站：用户拍下想买的物品，平台识别商品、在中国电商平台检索同款低价，
最后给出一条可以直接购买的链接。

**当前状态：v0.1.0 —— 只有框架骨架 + 一个产品介绍首页。**
拍照上传、AI 识图、比价、联盟跳转等业务功能都还没实现，代码里只留好了落点。

## 快速开始

```bash
# 0. 首次使用：从示例生成自己的数据库配置（dbconfig.py 不入库）
cp config/dbconfig.example.py config/dbconfig.py

# 1. 初始化数据库（建库建表 + 管理员，幂等；--drop 重建）
python3 scripts/init_db.py

# 2. 启动（Gunicorn + gevent，3 workers，端口 8004）
bash restart.sh

# 3. 健康检查（db=true 表示数据库也连通）
curl http://127.0.0.1:8004/api/health
```

默认管理员：`admin / admin123456`（上线前修改，或用 `DG_ADMIN_PASSWORD=xxx python3 scripts/init_db.py --drop` 重建）。

本地开发也可以直接跑 Flask：`FLASK_ENV=development PORT=8004 python3 src/web_server.py`。

## 目录

| 路径 | 说明 |
| --- | --- |
| `config/settings.py` | 应用行为参数（唯一随部署同步的 config 文件，全部支持 `DG_` 环境变量覆盖） |
| `config/dbconfig.py` | MySQL / Redis 连接信息（**不参与仓库与部署同步**，仓库只提供 `dbconfig.example.py`） |
| `config/llmconfig.py` | 模型 API Key，后续识图直接取用（**不参与仓库与部署同步**，仓库只提供 `llmconfig.example.py`） |
| `src/web_server.py` | 应用入口：session、请求钩子、蓝图注册、健康检查、错误页 |
| `src/common/db.py` | pymysql 封装：请求级连接复用、`query_*` / `execute` / `insert` / `transaction` |
| `src/common/auth.py` | 登录态与权限：`load_current_user` / `@login_required` / `@admin_required` |
| `src/common/utils.py` | 时间格式化、分页、账号校验、后台任务派发等通用助手 |
| `src/home/` | 公开首页（产品介绍，暂无业务数据） |
| `src/account/` | 注册 / 登录 / 登出 |
| `src/services/` | 业务服务层空壳，后续识图、商品检索、汇率换算放这里 |
| `src/templates/` | Jinja2 模板（`base.html` + 首页 + 账号 + 错误页） |
| `src/static/` | 原生 CSS / JS，无前端构建 |
| `scripts/init_db.py` | 建库建表、管理员种子（幂等，`--drop` 重建） |
| `docs/逻辑大纲.txt` | 产品与商业逻辑的思考（拍照识货 → 比价 → 导购的完整推演） |

## 命名与配置体系

| 项目 | 约定 |
| --- | --- |
| 中文名 | 拍照跨境代购 |
| 英文名 / 品牌 | **SnapGlobal** |
| 数据库 | `daigou` |
| 表前缀 | `dg_`（如 `dg_users`） |
| 环境变量前缀 | `DG_`（如 `DG_IMAGE_MAX_MB`） |
| 部署目录 | `/alidata/www/daigou` |
| 端口 | `8004` |

配置只有三层，互不混用：

- `settings.py`：站点名称、分页、账号限制、图片上传限制（业务参数，无密钥，随部署同步）
- `dbconfig.py`：数据库与 Redis 连接（密钥类，线上独立维护，部署时永不覆盖）
- `llmconfig.py`：模型 API Key（识图用，线上独立维护，部署时永不覆盖）

## 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `PORT` | `8004` | 监听端口 |
| `SECRET_KEY` | 自动生成并持久化到 `userdata/secret_key` | 多 worker 共享；线上也可显式设置 |
| `SESSION_TYPE` | `filesystem` | 多机部署可改 `redis`（配合 `REDIS_*`） |
| `DG_MAX_REQUESTS` | `1000` | worker 回收阈值，`0` 不回收 |
| `DG_WORKER_CONNECTIONS` | `50` | 单 worker 并发连接上限 |
| `DG_IMAGE_MAX_MB` | `10` | 单张上传图片上限（MB） |
| `DG_ADMIN_PASSWORD` | `admin123456` | 仅 `init_db.py` 建管理员时读取 |
| `LOG_LEVEL` | `INFO` | 日志级别 |

## 已经留好的框架能力

- Session 落文件（本地零依赖），线上可一键切 Redis
- 蓝图式模块划分：新功能在 `src/` 下新建包，在 `web_server.py` 注册即可
- 数据库封装：请求内连接复用、自动关闭、事务上下文、命名锁
- 登录态与两级角色（`admin` / `user`），账号禁用即时生效
- 统一错误页（403 / 404 / 500）、安全响应头、`/api/health` 健康检查
- `restart.sh` / `deploy.sh` / `gunicorn.conf.py`：本地与线上同一套启动、部署流程

## 后续路线

1. **拍照上传**：移动端调起相机、前端压缩、服务端校验（参数见 `settings.py`）
2. **AI 识图**：接多模态模型，输出品类 / 关键词 / 置信度（密钥见 `llmconfig.py`）
3. **同款检索与比价**：接淘宝客 / 多多进宝等联盟接口，按到手价排序
4. **多语言与到手价**：界面国际化，价格换算成用户所在国货币
5. **账号扩展**：收藏、识图历史、管理后台

## 部署

```bash
./deploy.sh                            # 同步 → 依赖有变化才装 → 建库 → 重启 → 验证
./deploy.sh --skip-db                  # 不动数据库
UPDATE_DEPENDENCIES=true ./deploy.sh   # 强制重装依赖
```

- `deploy.sh` 含服务器地址与 SSH 密钥路径，**不随仓库发布**，只在本地维护
- 首次部署全自动：生成 `config/dbconfig.py`（`DG_DB_*` 可覆盖）→ 建 venv → 装依赖 → 跑 `init_db.py`
  → 重启 → 校验 `/api/health` 的 `db` 字段与首页 → 注册 `@reboot` 开机自启
- 🔴 服务器系统 python3 只有 3.6，跑不了 Flask 2.3（要求 ≥3.8），线上必须走 venv
- 🔴 依赖必须能拿到 cp39 manylinux 轮子（CentOS 7 限制）：`gevent<25`、`urllib3<2`
- 管理员默认 `admin / admin123456`，**首次登录后立刻改密码**
- 部署失败会自动打印 `logs/gunicorn_error.log` 尾部，不会把挂着的站点报成成功
