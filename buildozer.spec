[app]
title = 国企官网招聘通
package.name = soerecruit
package.domain = org.china.soe
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,db
version = 1.0.0

# 手机端直接联网抓取与本地 SQLite 存储所需的 Python 依赖
requirements = python3,kivy==2.3.0,sqlite3,openssl,requests,urllib3,charset-normalizer,chardet,idna,certifi,beautifulsoup4,soupsieve

orientation = portrait
fullscreen = 0

# 开启安卓手机端直接联网权限
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 24
android.ndk = 25b
android.accept_sdk_license = True
android.archs = arm64-v8a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 0
