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
| `config/ali1688config.py` | 1688 开放平台 appkey / appsecret（**不参与仓库与部署同步**，仓库只提供 `ali1688config.example.py`） |
| `config/oauthconfig.py` | Google 登录的 client_id / secret（**不参与仓库与部署同步**，仓库只提供 `oauthconfig.example.py`） |
| `src/web_server.py` | 应用入口：session、请求钩子、蓝图注册、健康检查、错误页 |
| `src/common/db.py` | pymysql 封装：请求级连接复用、`query_*` / `execute` / `insert` / `transaction` |
| `src/common/auth.py` | 登录态与权限：`load_current_user` / `@login_required` / `@admin_required` |
| `src/common/utils.py` | 时间格式化、分页、账号校验、后台任务派发等通用助手 |
| `src/home/` | 公开首页（产品介绍，暂无业务数据） |
| `src/account/` | 注册 / 登录 / 登出 |
| `src/account/google.py` | Google 登录路由（授权跳转、回调、建号/绑定） |
| `src/scan/` | 拍照识货（上传页 + `/api/scan`） |
| `src/services/` | 业务服务层空壳，后续识图、商品检索、汇率换算放这里 |
| `src/services/sources/ali1688.py` | 1688 开放平台客户端（param2 签名）+ 商品映射 + 授权判定 |
| `src/services/ali1688_sync.py` | 1688 同步：授权过滤 → 价格锁定 → 图片转存 → 落库 |
| `src/services/pricing.py` | 成本价 → 前台零售价的定价规则（纯函数） |
| `src/services/media.py` | 商品图转存（域名白名单 + 文件头校验） |
| `scripts/sync_1688.py` | 1688 同步 CLI（`--dry-run` 可演练） |
| `docs/1688对接.md` | 1688 对接运行手册（申请、配置、同步、排错） |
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
| 部署目录 | `/opt/daigou` |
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

## 拍照识货（第一期，已上线）

流程：**拍照/选图 → 千问视觉识图 → 关键词 → 商品列表（当前 mock）→ 美元到手价 → 站内结账**。
用户全程不接触淘宝/拼多多的页面：商品只在站内展示「货源来自哪个平台」，点「Pay now / 点击付款」进入站内结账。

| 位置 | 说明 |
| --- | --- |
| `src/scan/__init__.py` | 路由：`GET /scan` 页面、`POST /api/scan` 识图接口（校验、限流、落盘） |
| `src/services/vision.py` | 千问 VL（DashScope OpenAI 兼容接口）；无 Key 时自动走 `MockVision` |
| `src/services/catalog.py` | 商品检索（mock 数据），按到手价升序；换真实联盟接口只需改 `search()` |
| `src/services/fx.py` | USD/CNY 汇率（第一期固定值，`DG_USD_CNY` 可覆盖） |
| `src/services/i18n.py` | 中英文案，默认英文（面向美国用户），`?lang=zh` 切换 |
| `src/templates/scan/index.html` | 上传 + 结果页（单页，无前端构建） |
| `src/static/js/scan.js` | 客户端压缩（长边 1600 / JPEG 0.85）、上传、渲染 |

配置（`config/llmconfig.py`，不入库）。**任何 OpenAI 兼容的视觉模型都能用**，只换 `provider` + `api_key`：

```python
LLM_MODELS = {'vision': {
    'provider': 'dashscope',      # dashscope | zhipu | openai | custom
    'api_key': 'sk-xxx',
    'base_url': '',               # 留空用 provider 默认
    'model': '',                  # 留空用 provider 默认
    'timeout': 60,
}}
```

| provider | 默认 base_url | 默认模型 | 说明 |
| --- | --- | --- | --- |
| `dashscope` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-vl-max` | 阿里云百炼 / 千问，新用户 90 天免费额度（华北2 北京） |
| `zhipu` | `https://open.bigmodel.cn/api/paas/v4` | `glm-4v-flash` | 智谱 GLM-4V，**该模型官方免费**，手机号注册即可 |
| `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | 需要海外网络与付费额度 |
| `custom` | 自己填 | 自己填 | Ollama / vLLM / SiliconFlow / OpenRouter 等任何兼容服务 |

测一张图（不落盘、只在本次进程生效）：

```bash
python scripts/test_vision.py                          # 用内置示例图
python scripts/test_vision.py photo.jpg                # 用自己的图
python scripts/test_vision.py --provider zhipu --key sk-xxx
```

- 也可以不改文件，用环境变量（优先级更高）：`DG_VISION_PROVIDER` / `DG_VISION_API_KEY` / `DG_VISION_BASE_URL` / `DG_VISION_MODEL`，旧的 `DASHSCOPE_API_KEY` 仍然兼容。
- **改 Key 不需要重启服务**：程序按 `config/llmconfig.py` 的修改时间自动重新加载。
- **没有 Key 也能跑**：自动使用 mock 识图，页面标注 `Demo`，便于先验证流程。
- 模型调用失败（断网 / Key 失效 / 超时）会**降级到 mock**并在结果页提示，不会把用户卡住。
- 演示时固定 mock 场景：`DG_MOCK_SCENARIO=sneakers`（可选 `tote` / `earbuds`）。
- 上传的图片存 `userdata/uploads/`，每次识图结果存 `userdata/scans/`（都已被 `.gitignore` 忽略）。

接口返回（`POST /api/scan`，multipart 字段名 `photo`）：

```json
{"ok": true, "mode": "dashscope|zhipu|openai|custom|mock|mock-fallback", "scan_id": "...",
 "detected": {"category": "...", "keywords_zh": [], "keywords_en": [], "confidence": 0.86},
 "products": [{"platform": "pdd", "title_en": "...", "image": "/static/img/products/tote-2.jpg",
                "price_usd": 2.79, "ship_usd": 1.69, "total_usd": 4.48}],
 "meta": {"usd_cny": 7.12, "elapsed": 0.8}}
```

已知边界（第一期刻意不做）：

- 商品与卖家是 mock 数据，不是淘宝/拼多多实时价格；接真实接口需要联盟资质 + 媒体备案（本期刻意不对接）。
- 结账是**演示支付**：确认后订单直接记为 `paid` 并写入 `dg_orders`，不发生真实扣款；对接真实通道见后续路线。
- 不向用户暴露任何淘宝/拼多多外链（接口里也不返回 `url` 字段）。
- 到手价不含关税/税费，页面已标注；美国 de minimis 规则变化后需要按品类重算。
- 不做代下单（平台不对第三方开放下单接口）；真实支付通道需持牌机构或 Stripe/PayPal + 海外主体。



## 商品详情页

`/product/<product_id>` —— 从首页橱窗的图片/标题、识图结果的缩略图点进来：

| 区块 | 内容 |
| --- | --- |
| 顶部 | 大图、标题、货源平台、卖家 / 评分 / 已售、到手价（含运费拆分）、**码数选择**、Pay now |
| 码数 | 鞋类给 US 6–12（12 个码）、服饰类给 S–XXL（5 个码），**不同码数价格不同**（冷门码略贵）；包袋/耳机等无码数则不显示。切换码数即时改价，付款链接带 ?size=，订单里也会记下尺码 |
| 商品简介 | 由标题 + 平台 + 到手价规则生成的说明文案（五语种） |
| 功能介绍 | 4 条：发货时效、卖家与评分、已售数量、到手价承诺（按商品 id 稳定生成） |
| 价格历史 | 最近 12 个月到手价的 **SVG 折线图**（面积渐变 + 数据点 + 当前/最低/最高/均价 + 比最高价少付多少），纯服务端渲染，不依赖任何图表库 |

商品快照会同时写进 `dg_products` 表，所以**详情页 / 结账页的链接可以直接分享**，对方没有你的会话也能打开。

历史价由 `src/services/product_detail.py` 按商品 id 确定性生成（同一个商品每次打开曲线一致），
接真实数据后把 `price_history()` 换成真实价格序列即可，模板不用动。

## P0：交易闭环与数据源适配

### 1. 收货信息与订单状态

结账页收集收件人 / 国家 / 州 / 城市 / 邮编 / 地址两行 / 电话，存进 `dg_orders.address`（JSON）。
订单状态按 **paid → sourcing → shipped → delivered** 流转，另可 `cancelled` / `refunded`；
每次变更写入 `dg_order_events`，订单页按时间线展示。管理员登录后可在订单页直接推进状态。

### 2. 订单查询鉴权

`/order/<order_no>` 不再"有单号就能看"：只对**下单时的会话**、**订单本人**（`user_id` 或邮箱）或管理员开放，
其他人会被带到 `/order/lookup`，必须**订单号 + 下单邮箱**同时匹配才能查看；订单页邮箱一律打码（`a***@example.com`）。

### 3. 商品数据源适配层

- `src/services/sources/`：一个平台一个文件，统一接口 `search_by_keyword()` / `search_by_image()`
- `src/services/catalog.py`：只做 **聚合 → 去重 → 排序 → 降级**
- 开关：`DG_CATALOG_MODE=auto|live|mock`、`DG_LIVE_SOURCES=ali1688`、`DG_SOURCE_TIMEOUT=3`
- 1688 数据源已就位（fixture 联调，无需 Key）：`tests/fixtures/1688_search.json`
- 字段约定见 [`docs/数据源字段约定.md`](docs/数据源字段约定.md)

### 4. 用户中心

`/account/`：**识图记录 / 我的订单 / 收藏** 三个 Tab。识图结果在登录后写入 `dg_scans`；
详情页可收藏，数据在 `dg_favorites`；订单按 `user_id` 或邮箱匹配。

### 5. 合规静态页

`/privacy`、`/terms`、`/shipping-returns`、`/cookies`，页脚有入口。内容明确写了
**上传图片只用于识别、不公开**、演示环境不收款、Cookie/localStorage 的具体用途。

### 单测

```bash
python -m unittest tests.test_sources -v
```

覆盖：数据源字段契约、1688 fixture 映射、mock/live/auto 三种模式与降级、去重与排序。

## P2：1688 对接（货源 → 本站商品）

完整运行手册见 [`docs/1688对接.md`](docs/1688对接.md)，这里只列最短路径：

```bash
cp config/ali1688config.example.py config/ali1688config.py   # 填 appkey/appsecret
python scripts/init_db.py                                    # 建 dg_1688_catalog
python scripts/sync_1688.py --dry-run --keyword 帆布鞋        # 先看会同步什么
python scripts/sync_1688.py --keyword 帆布鞋 --limit 50
DG_ALI1688_MODE=catalog bash restart.sh                     # 前台改读本地同步表
```

三件必须知道的事：

1. **只上架有授权的货**。同步时强制保留 `authorized=True`（跨境专供 / 分销标记），
   普通 1688 商品不授权第三方站点展示，一律丢弃；`--allow-unknown` 才放行并标记未授权。
2. **价格锁定**。成本 → 加价率 → 凑 `.99` → 写 `price_locked_at`，
   `DG_ALI1688_PRICE_LOCK_DAYS`（默认 30 天）内供应商改价不影响前台；锁价低于成本时立即重算。
3. **图片转存**。alicdn 防盗链 + 图片版权，同步时下载到 `src/static/img/mirror/1688/`，
   只允许 alicdn 的 https 地址，校验 Content-Type / 大小 / 文件头。

没有 Key 也能验证过滤逻辑：`DG_1688_FIXTURE=tests/fixtures/1688_search.json`（fixture 无授权标记，会被全部挡掉）。

单测：`python -m unittest tests.test_ali1688 -v`（不联网、不连库）。

## P1：邮件通知 / 订单自动推进 / 超时提醒 / 价格提醒

### 邮件通知

`src/services/mailer.py` 支持两种后端：

| 后端 | 行为 |
| --- | --- |
| `console`（默认） | 不真发信，写成 `.eml` 到 `userdata/emails/YYYYMMDD/`，本地开发/测试用 |
| `smtp` | 读 `config/mailconfig.py`（已 gitignore）或 `DG_SMTP_*` 环境变量，真实发信 |

已接四种业务邮件（下单确认、状态变更、paid 超时提醒、价格提醒），全部带 HTML 版本与订单/商品链接。
注册页现在可以填**邮箱（选填）**，用于订单通知和价格提醒。

### 订单自动推进 + 超时提醒

```bash
python scripts/order_worker.py --dry-run   # 只打印
python scripts/order_worker.py             # 真执行
```

| 阈值（config/settings.py，可 DG_ 环境变量覆盖） | 默认 |
| --- | --- |
| `DG_AUTO_SOURCING_HOURS` paid → sourcing | 24h |
| `DG_AUTO_SHIP_HOURS` sourcing → shipped | 72h |
| `DG_AUTO_DELIVER_HOURS` shipped → delivered | 168h |
| `DG_PAID_REMINDER_HOURS` paid 超时提醒（只发一次） | 12h |

### 价格提醒

详情页「Price alert」提交邮箱 + 目标价 → 写入 `dg_price_alerts`；账户中心新增「价格提醒」Tab 可查看/取消。

```bash
python scripts/price_alert_worker.py --dry-run
python scripts/price_alert_worker.py
```

定期跑（Windows 计划任务示例）：

```powershell
schtasks /Create /SC HOURLY /TN "SnapGlobal workers" /TR "D:\跨境电商\daigou\venv\Scripts\python.exe D:\跨境电商\daigou\scripts\order_worker.py && D:\跨境电商\daigou\venv\Scripts\python.exe D:\跨境电商\daigou\scripts\price_alert_worker.py"
```

### 单测

```bash
python -m unittest tests.test_sources tests.test_p1 -v
```

## P1 追加：地址簿 / 改密码 / UTC 时间

### 地址簿

`/account/addresses`：新增、编辑、删除、设为默认（新表 `dg_addresses`）。
结账页登录用户会：
- 自动带出默认地址预填
- 顶部「Ship to a saved address」可直接选已保存地址（选中后新地址表单自动置灰、跳过校验）
- 用新地址时勾选「保存到地址簿」即入库

### 修改密码

`/account/password`：校验当前密码、长度、两次一致、新密码不能与旧密码相同。

### 时间统一 UTC

- 数据库连接固定 `SET time_zone='+00:00'`，所有 `NOW()` 都是 UTC
- 页面用 `utc_iso` 过滤器输出 ISO 时间，前端 `app.js` 按**浏览器本地时区**显示
- worker 的阈值判断也统一用 UTC
- 时区显示覆盖：订单时间线、账户中心（订单/识图记录/价格提醒）

## P1 第二批：多币种 / 识图分享 / 筛选反馈 / 标题多语 / 后台

### 汇率与多币种（P1-6）

- `src/services/fx.py`：frankfurter.app 每日汇率（24h 缓存到 `userdata/cache/fx.json`，失败回落内置值）
- 支持 USD / EUR / GBP / CAD，顶栏切换（`/currency/<code>`，写 session + cookie）
- 首页、详情、结账、订单、搜索结果、账户中心全部按展示币种渲染
- 订单记录下单时币种、汇率、本币金额（`dg_orders.currency/fx_rate/total_local`）
- 结账页提示关税与当地税费不含在内

### 交易邮件（P1-7）

已在下单、状态变更（含 shipped）、超时提醒、价格提醒时发送；`console` / `smtp` 双后端，
配置在 `config/mailconfig.py`，发送失败只记日志，不影响下单。

### 识图结果页 / 分享 / 清理（P1-8）

- 每次识图（含匿名）都写 `dg_scans`，生成只读分享页 `/scan/<scan_id>`
- `/scan` 结果页可一键复制分享链接
- `scripts/cleanup.py --days 30`：清理 30 天前的上传图片、识图 JSON、`dg_scans` 记录

### 结果页可信度（P1-9）

- 分享页支持筛选：平台 / 价格区间 / 最低销量 / 排序（价格、销量、评分）
- 结果 `meta` 带 `fetched_at`（抓取时间）与币种
- 每个商品有「不是同款」按钮，写 `dg_feedback`，为以后同款聚类积累标注

### 标题多语化（P1-10）

- `src/services/translate.py`：复用识图 provider 的 key，文本模型默认 `glm-4-flash`
- 翻译结果存进商品快照 `title_i18n`（`dg_products.payload`），页面按语言取，失败回退英文
- 批量脚本：`python scripts/translate_titles.py --limit 50`

### 首页写入优化（P1-11）

- 首页不再批量 `INSERT ... ON DUPLICATE KEY UPDATE`，只读 mock 数据 + 120 秒内存缓存
- 详情页找不到快照时从橱窗兜底 `catalog.find_product()` 并记住，链接照常可用

### 运营后台（P1-12）

`/admin/`（仅 admin 角色）：
- 今日识图数 / 订单数 / GMV / 总订单 / 用户数 / 反馈数
- 订单列表（状态、关键词筛选）+ 直接改状态（发通知邮件）
- 用户列表 + 禁用/启用（不能禁用自己或其他 admin）
- 最近识图记录

## P2：体验、安全、SEO 与性能

### 尺码库存 + 尺码表 + 手机购买条

- 每个码数有确定性库存，缺货码置灰、划线、不可点（`product_detail.size_variants()`）
- 详情页「Size guide」对照表：鞋 US/EU/脚长，服饰 S–XXL 胸围/衣长
- 手机端（≤720px）底部固定购买条：显示当前码数与总价，随选码同步

### 搜索页

`/search` 改为服务端渲染：平台、价格区间筛选 + 价格/销量/评分排序 + 分页（12 条/页），
筛选条件与页码都保留在 URL 里，可直接分享。

### 安全

- **CSRF**：所有 POST 表单带 `_csrf`，fetch 用 `X-CSRF-Token`；无 token 直接 400
- **登录/注册/找回限流**：登录 10 次/15 分钟、注册 20 次/小时、找回 5 次/小时
- **密码找回**：`/account/forgot` 发邮件链接（30 分钟有效、一次性），`/account/reset/<token>` 重设
- 安全响应头补齐 Permissions-Policy，HTTPS 下加 HSTS

### SEO

- `/robots.txt`、`/sitemap.xml`（首页 + 合规页 + 最多 500 个商品）
- 每页 canonical、hreflang（5 语言 + x-default）、Open Graph / Twitter Card
- 商品详情页输出 schema.org `Product` JSON-LD（含价格、币种、库存）

### 性能

- 文本响应 gzip（>500 字节自动压缩）
- 静态资源缓存：图片 7 天、css/js 10 分钟

### 商品评价

- 详情页评价区：登录用户打分（1–5★）+ 文字，按用户去重可修改
- 显示平均分、评价数、最新评价；表 `dg_reviews`

### 标题多语化补齐

`scripts/translate_titles.py` 已把全部商品标题翻成 es/fr/de（31 个商品，缓存复用）。

## 识别品类收敛与图片匹配

### 只展示同类商品

识图结果会先归一化到子品类，再**只返回同一子品类**的商品：

| 子品类 | 触发关键词（中/英） |
| --- | --- |
| `headset` 头戴式 | 头戴、耳罩、over-ear、headphones、headset |
| `earbuds` 入耳式 | 入耳、耳塞、earbud、tws、airpods、真无线 |
| `keyboard` | 键盘、keyboard、keycap |
| `mouse` | 鼠标、mouse |
| `sneakers` | 鞋、sneaker、shoe、靴 |
| `tshirt` | T恤、short sleeve、shirt、卫衣 |
| `watch` | 手表、手环、watch、smartwatch |
| `backpack` | 双肩包、背包、backpack |
| `tote` | 托特、帆布包、tote、handbag |

实测：上传键盘照片 → 识别「Black Plastic Keyboard」→ 6 个键盘商品，全部 `keyboard-*.jpg`；
上传头戴耳机照片 → 只出头戴式，不会混入入耳式；上传入耳式 → 只出入耳式。
结果页会显示 `Only Keyboards` 之类的收敛标签。

### 图片与品类一致

| 品类 | 图片来源 |
| --- | --- |
| sneakers / tote / earbuds | Wikimedia Commons 实拍（原有 24 张） |
| keyboard / headset | Wikimedia Commons 实拍裁剪生成变体 |
| mouse / tshirt / watch / backpack / generic | `scripts/build_catalog_images.py` 本地生成的同风格示意图 |

> 说明：淘宝/拼多多的商品图有防盗链和版权限制，不能直接抓取热链。接入 1688/联盟 API 后，
> `image` 字段直接换成平台给的商品图即可，前端与字段不用改。
> 图片重建脚本：`python scripts/build_catalog_images.py`。
## 首页（深色商城风格）

`/` 是一屏深色商城首页，数据来自 `src/services/catalog.py` 的 `marketplace_feed()`：

- **三排斜向自动滚动橱窗**：纯 CSS `animation`（34s / 42s / 38s 一轮），相邻排反向滚动，`prefers-reduced-motion` 下自动停止
- **悬停定格**：鼠标停在哪张卡片，哪张就地定住（橙色描边 + 抬高阴影），同一排其余卡片继续滚动；移开后 0.32s 平滑归队（`src/static/js/app.js`）
- **海内外价对比**：每张卡片同时给出「美国零售价」（模拟值 = 中国到手价 × 1.8~3.2，`.99` 结尾）与「中国到手价」，并按差额算出「省 X%」
- **搜索**：`GET /search?q=` 直接出一屏结果（第一期复用 mock 检索，不调模型），首页搜索框与分类胶囊都指向它
- **亮 / 暗主题**：顶栏右侧按钮切换，写 `html[data-theme="light"]` 并存 `localStorage`，默认暗色；全站页面（首页 / 识图 / 登录 / 错误页）同步生效
- **商品实拍图**：24 张自由授权实拍图（Wikimedia Commons）在 `src/static/img/products/`，按商品标题一一对应；缺图时自动回退 emoji，来源见 `src/static/img/products/CREDITS.md`

## 多语言（五种）

支持 **English / 中文 / Español / Français / Deutsch**，切换入口有两个：

- 首页 hero 右上角一排语言胶囊（当前语言高亮）
- 顶栏 🌐 菜单（所有页面都有，显示当前语言代码）

实现要点：

| 位置 | 说明 |
| --- | --- |
| `src/services/i18n.py` | 英文 / 中文文案 + `normalize()`（`fr-CA` → `fr`）、`t(lang, key)` 调用入口 |
| `src/services/locales.py` | 西 / 法 / 德语三个语言包，合并进 `STRINGS`；`LANGUAGES` 定义菜单顺序与母语名 |
| 切换方式 | `?lang=es` → 写 `session['lang']`，保持当前页面的其它查询参数（如 `q=`） |
| `html lang` | 跟随当前语言输出（中文为 `zh-CN`，其余为 `es` / `fr` / `de`） |
| 缺失文案 | 回退英文（`t()` 内置），新增语种只需往 `locales.py` 补 dict |
| 持久化 | `session['lang']` + `lang` cookie 双保险；HTML 响应带 `Cache-Control: no-store`，避免切换后看到缓存的旧语言页面 |

已知边界：**商品标题 / 店铺名目前只有中英文**（mock 数据），其它语种回退显示英文；真实联盟接口返回的原始标题本来就是中文，届时需要按语种做一层标题翻译。

橱窗数据全部是演示数据，接真实联盟接口后 `marketplace_feed()` 内部换成真实价格即可，模板不用动。

## Google 登录

登录页在配置了 Google OAuth 之后会多出 `Continue with Google` 按钮（没配置时按钮自动隐藏，不影响账号密码登录）。

| 项 | 说明 |
| --- | --- |
| 路由 | `GET /account/google` 发起授权；`GET /account/google/callback` 接回调 |
| 服务层 | `src/services/google_oauth.py`：拼授权地址、换 token、取 userinfo（只用 requests，无额外依赖） |
| 用户表 | `dg_users` 新增 `email` / `provider` / `provider_uid` / `avatar_url`，`scripts/init_db.py` 会自动补列补索引（幂等） |
| 认人规则 | 优先按 `(provider, provider_uid)` 找；找不到且邮箱已存在 → 绑定到那个本地账号；否则新建（用户名取邮箱前缀、昵称取 Google 名字，冲突自动加序号） |
| 安全 | state 随机 + `hmac.compare_digest` 校验、10 分钟过期、只接受 `email_verified` 的账号、可选 `allowed_domains` 白名单 |
| 第三方信息 | 只存 sub / email / name / picture，不存 token，不写日志里的密钥 |

### 配置步骤

1. Google Cloud Console → 新建项目 → **API 和服务 → OAuth 同意屏幕**：填应用名、支持邮箱，发布状态先选「测试」即可
2. **凭据 → 创建凭据 → OAuth 客户端 ID → Web 应用**
3. 「已获授权的重定向 URI」里**精确**填（本地开发）：

   `
   http://127.0.0.1:8004/account/google/callback
   `

   线上换成 `https://你的域名/account/google/callback`；差一个字符都会报 `redirect_uri_mismatch`
4. 把客户端 ID / 密钥填进 `config/oauthconfig.py`（或直接用环境变量）：

   `python
   GOOGLE_OAUTH = {
       'client_id': 'xxx.apps.googleusercontent.com',
       'client_secret': 'GOCSPX-xxx',
       'redirect_uri': '',          # 留空 = 按请求 host 自动拼
       'allowed_domains': [],       # 例如 ['yourcompany.com'] 限制企业邮箱
   }
   `

   环境变量：`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI`

### 本地联调（不碰真 Google）

仓库带了一个假 IdP：`scripts/dev_fake_google_idp.py`（**只用于开发**，跑在 127.0.0.1:9000）。
把它和站点一起启动，用环境变量把三处地址指过去即可完整走通登录：

`powershell
# 终端 1
python scripts/dev_fake_google_idp.py

# 终端 2
set GOOGLE_CLIENT_ID=test-client
set GOOGLE_CLIENT_SECRET=test-secret
set GOOGLE_REDIRECT_URI=http://127.0.0.1:8004/account/google/callback
set GOOGLE_AUTH_URL=http://127.0.0.1:9000/authorize
set GOOGLE_TOKEN_URL=http://127.0.0.1:9000/token
set GOOGLE_USERINFO_URL=http://127.0.0.1:9000/userinfo
python src/web_server.py
`

假 IdP 默认返回 `alice.wong@example.com`，可用 `FAKE_EMAIL` / `FAKE_SUB` / `FAKE_NAME` 覆盖。
**线上不要设置这几个 `GOOGLE_*_URL`**，默认值就是 Google 官方地址。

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

**线上环境**（已部署，2026-12-01）

| 项目 | 值 |
| --- | --- |
| 服务器 | 阿里云轻量应用服务器 · Alibaba Cloud Linux 4 · Python 3.11.6 · MySQL 8.0.46 |
| 公网地址 | `http://112.126.88.60:8004/`（需在控制台防火墙放行 8004，见下方红字） |
| 代码目录 | `/opt/daigou`（同一目录下 `venv/`、`logs/`、`userdata/`） |
| 进程 | systemd 服务 `daigou`：`gunicorn` + gevent，3 worker，`Restart=always`，开机自启 |
| 数据库 | `daigou`（MySQL 账号 `daigou_app`，仅对该库有权限；root 凭据不落盘到项目里） |
| 配置 | `config/dbconfig.py`、`config/llmconfig.py`、`config/service.env` 只在服务器上生成 |

```bash
./deploy.sh                  # 同步 → 依赖有变化才装 → 写配置 → 建库 → 重启 → 验证
./deploy.sh --skip-db        # 不动数据库
FORCE_DEPS=true ./deploy.sh  # 强制重装依赖
```

- `deploy.sh` 走 SSH 密钥认证（`admin@112.126.88.60`，密钥 `~/.ssh/syppo_deploy`，admin 有免密 sudo），
  **含服务器地址，不随仓库发布**；本机 Windows 没有 sshpass，脚本在 Git Bash 里跑（`bash deploy.sh`）
- 只同步运行期文件（`venv/`、`logs/`、`userdata/`、`__pycache__/` 与线上密钥配置全部排除），
  线上的 `dbconfig.py` / `llmconfig.py` / `service.env` **部署时永不覆盖**
- `SECRET_KEY` 落在 `config/service.env`，只生成一次（多 worker 共享、重启不丢会话）；
  管理员初始密码落在 `config/.admin_password`（仅 root 可读），首次登录后请立刻改密
- 运维命令：
  ```bash
  sudo systemctl status daigou
  sudo systemctl restart daigou
  sudo journalctl -u daigou -n 50
  tail -f /opt/daigou/logs/gunicorn_error.log
  ```
- 🔴 **外网打不开先看控制台防火墙**：本机系统防火墙（iptables/firewalld）是关的，
  拦包的是轻量应用服务器的「防火墙」。控制台 → 实例 → 防火墙 → 添加规则（TCP、8004、0.0.0.0/0）
- 🔴 服务器系统 `python3` 是 3.11，但线上仍走 `venv`：依赖装在项目内，不污染系统环境
- 🔴 `requirements.txt` 里的 `gevent<25`、`urllib3<2` 上界是给旧机器的兜底，本机 3.11 装的是
  可以拿到 wheel 的版本；加新依赖前先在服务器上试装
- 本地开发照旧用 `restart.sh`（`daemon=True` 后台跑）；线上由 systemd 托管，
  部署时用 `gunicorn.systemd.conf.py`（由 `deploy.sh` 生成，覆盖 `daemon=False` 前台运行）
- 部署失败会自动打印 `systemctl status` 与 `logs/gunicorn_error.log` 尾部，不会把挂着的站点报成成功

