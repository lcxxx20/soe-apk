# 全国国企官网招聘直通车 (Android APK 工程包)

本工程包含手机端直接联网抓取各大国企/央企官方网站招聘公告的完整代码与 APK 打包配置：

- `main.py`：主程序（等同于 `soe_recruitment_app.py`，符合 Kivy/Buildozer 安卓打包入口规范）。
- `buildozer.spec`：Android 打包配置文件（已配置 `INTERNET` 联网权限、`requests`、`beautifulsoup4` 与 `arm64-v8a` 架构）。
- `.github/workflows/build_apk.yml`：GitHub Actions 免本地环境云端一键生成 `.apk` 工作流。

## 方式一：使用 GitHub Actions 免配置一键生成 APK（推荐）
1. 在 GitHub 新建一个仓库，将本压缩包解压后的所有文件（含 `.github` 文件夹）上传至仓库。
2. 点击仓库顶部的 **Actions** 标签页，触发 **Build Android APK** 工作流。
3. 等待编译完成后，在页面底部的 **Artifacts** 区域即可直接下载编译好的 `soe-recruitment-android-apk`（内含可直接安装到安卓手机的 `.apk` 文件）。

## 方式二：在本地 Linux / WSL2 环境打包 APK
```bash
pip install buildozer cython
buildozer android debug
```
编译完成后，生成的 `.apk` 文件位于 `bin/` 目录下，发送至安卓手机即可安装运行。
