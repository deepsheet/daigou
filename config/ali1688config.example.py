# -*- coding: utf-8 -*-

"""
1688 开放平台密钥示例配置

用法：
    cp config/ali1688config.example.py config/ali1688config.py
然后填入自己的 appkey / appsecret（config/ali1688config.py 已被 .gitignore 忽略）。
改完不需要重启服务，程序按文件修改时间自动重新加载。

也可以完全不改文件，用环境变量（优先级更高）：
    DG_1688_APP_KEY / DG_1688_APP_SECRET / DG_1688_ACCESS_TOKEN
    DG_1688_API_HOST / DG_1688_NAMESPACE / DG_1688_SEARCH_API / DG_1688_DETAIL_API

接口名（namespace / search_api / detail_api）不是固定的：
不同解决方案（跨境采购、分销、商品管理）给的接口不一样，
以开放平台「控制中心 → 应用详情 → 接口权限」里显示的名字为准，填到下面即可。
"""

ALI1688 = {
    # 应用详情页拿到的 AppKey / AppSecret（自用型应用即可）
    'app_key': '',
    'app_secret': '',

    # 需要用户授权的接口要带 access_token（自用型走「单用户授权」）
    'access_token': '',

    # 网关地址，一般不用改
    'api_host': 'https://gw.open.1688.com',

    # 接口命名空间与接口名
    'namespace': 'com.alibaba.product',
    'search_api': 'alibaba.product.search',
    'detail_api': 'alibaba.product.get',

    # 单次请求超时（秒）
    'timeout': 8,
}
