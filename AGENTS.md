# AGENTS.md — sogetsu_online

本仓库维护 [sogetsu.online](https://sogetsu.online/) 的静态站点。核心有两块：

1. **主站入口**：`site/index.html` 是首页，只提供跳转。新增对外入口改这一页。
2. **有声书**：把《智慧读本一》《智慧读本二》做成可在线播放的有声书，发布在 `/audiobook/`，可切换云健（男中音）、晓晓（女声）。

界面文案使用简体中文。

## 目标站点

线上站点是 `https://sogetsu.online/`。本仓库部署上去的页面：

| 路径 | 内容 |
| --- | --- |
| `/` | 首页导航 |
| `/speedtest/` | 本机到服务器的下行测速 |
| `/audiobook/` | 智慧读本有声书 |

首页另有一链到 `https://poker.sogetsu.online/`，该站点不在本仓库。

服务器上的站点根目录是 `ubuntu@sogetsu.online` 家目录下的 `cdn/`。`site/` 的内容与线上 URL 一一对应。

## 工程结构

| 路径 | 说明 |
| --- | --- |
| `site/` | 发布源。构建与部署都从这里取文件 |
| `site/index.html` | 首页，手写 |
| `site/speedtest/` | 测速页 |
| `site/audiobook/` | 有声书发布物：播放页、两套音色的 mp3、目录与播放列表 |
| `dist/` | `site/` 的本地镜像，已 gitignore |
| `audiobook/source/` | 源 PDF |
| `audiobook/*.py` | 有声书流水线 |
| `audiobook/work/` | 中间文件（版面、分块音频、断点状态），已 gitignore |

有声书由脚本生成：`structure.py` 从 PDF 抽文本，`build_chapters.py` 分章并规划 mp3，`synthesize.py` 用 edge-tts 合成到 `site/audiobook/云健/` 与 `site/audiobook/晓晓/`，`make_player.py` 生成 `site/audiobook/index.html`。改有声书内容走这些脚本。

## 构建

`build.bat`（Windows）或 `build.sh` 把 `site/` 整目录镜像到 `dist/`，并删除 `dist/` 里已不在 `site/` 的文件。`dist/` 只用于本地查看构建结果，不参与部署。

## 部署

两条脚本都把 `site/` 同步到 `ubuntu@sogetsu.online` 的 `cdn/`，会覆盖服务器上的对应文件。有声书音频体积大，确认要发布再执行。

- `deploy.bat`：先跑 `build.bat`，再用 `scp` 上传到 `cdn/`。
- `deploy.sh`：用 `rsync` 上传到 `~/cdn/`，并设置 `chmod 755`、`chown lighthouse:lighthouse`。
