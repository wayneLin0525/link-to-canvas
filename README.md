# Link to Canvas

**把长视频和播客变成一张可以边读边听的脑图。** 给 Agent 一条 YouTube、B 站长视频链接，或一份播客音频文件。打开生成的离线画布，先看内容简介，再点一个话题，逐字稿和播放器就会一起跳到对应段落。英文口播附逐段中译，Markdown 全文与 XMind 脑图也可单独使用。

[体验示例画布](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/index.html) · [快速开始](#快速开始)

## 看一遍，再动手试试

两份原创短样例分别演示视频回看和播客回听。点击动图可看带原声的操作实录。

| 视频 · 一条折线，两种纵轴 | 播客 · 八个鼓点，两种重音 |
| --- | --- |
| [![视频画布实录：点选纵轴章节，查看折线图和双语逐字稿](docs/video/preview.gif)](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/index.html#video) | [![播客画布实录：点选重音章节，定位逐字稿并回听鼓点](docs/podcast/preview.gif)](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/index.html#podcast) |
| 点「把纵轴从 46 画起」，回到 **00:09** 看同一组数字怎样画出更陡的线。 | 点「重音挪到偶数拍」，从 **00:13** 听讲解和第二组鼓点。 |
| [▶ 看有声演示](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/index.html#video) · [打开视频画布 →](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/video/index.html) | [▶ 看有声演示](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/index.html#podcast) · [打开播客画布 →](https://htmlpreview.github.io/?https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/487456315e5723b440a6518c2c99b45ca9510e9f/docs/podcast/index.html) |

## 快速开始

**首次使用**，把这句话发给能运行本地命令、读写文件的 Agent：

> 请安装 https://github.com/wayneLin0525/link-to-canvas 的命令行工具和配套 Skill，运行环境检查。

**安装后**，直接发素材即可，例如：

> 用 link-to-canvas 处理这期访谈：〈粘贴长视频链接，或提供播客音频文件路径〉

成品默认在主目录的 `LinkToCanvas/` 下。打开对应文件夹里的 HTML 即可阅读。复制到其他设备时，请一起复制媒体文件，以便在画布中回放。

<details>
<summary>手动安装与命令行用法</summary>

准备 Git 和 uv，在终端运行：

```sh
uv tool install --python 3.13 'git+https://github.com/wayneLin0525/link-to-canvas.git'
link-to-canvas doctor
```

按使用的客户端选择一条命令：

```sh
# Codex
link-to-canvas install-skill --dir ~/.agents/skills

# Claude Code
link-to-canvas install-skill --dir ~/.claude/skills
```

若终端找不到命令，运行 `uv tool update-shell` 并重新打开终端。也可以在 Python 3.11+ 虚拟环境中用 `python -m pip install 'git+https://github.com/wayneLin0525/link-to-canvas.git'` 安装。

直接调用命令行时，`run` 生成底稿并返回 `job` 路径。Agent 按编辑规则校对、翻译并补全简介和大纲后，再运行 `finish` 生成成品。[Skill 说明](skills/link-to-canvas/SKILL.md) · [编辑规则](skills/link-to-canvas/references/editorial.md)

```sh
link-to-canvas run './interview.mp3' --language en
link-to-canvas finish '<run 返回的 job 路径>'
```

</details>

## 哪些 Agent 和系统可以用？

| 使用环境 | 接入方式 |
| --- | --- |
| 能加载 Skill 的本地 Agent，如 Codex、Claude Code | 安装配套 Skill，允许执行命令和读写文件，即可用自然语言发起任务。 |
| 有终端和文件权限的其他 Agent | 让它读取 [SKILL.md](skills/link-to-canvas/SKILL.md)，按其中的编辑规则调用命令行工具。 |
| 只能聊天的助手 | 可以协助校对已有文本。下载、转写和生成文件需要有终端和文件权限的运行环境。 |

完整流程已在 Apple Silicon Mac、Python 3.13 和 Chromium 上验证。项目要求 Python 3.11+，Windows 和 Linux 目前待端到端验证。

## 可以处理哪些素材？

| 素材 | 可以提供什么 |
| --- | --- |
| 视频 | YouTube、B 站链接，或本地 MP4、MOV、WebM 等文件。B 站分 P 请保留链接中的 `?p=2` 等参数。 |
| 播客与录音 | 带公开音频地址的单集页、音频直链、RSS，或本地 MP3、M4A、WAV 等文件。RSS 有多集时，同时提供单集标题。 |
| 博客与文章 | 带正文的公开网页或本地 HTML 文件。画布按原文段落定位。[示例文章](https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/main/examples/mint.html) |

## 使用注意

- **长音视频**默认用本机 CPU 转写，首次需要联网下载 Whisper 模型。处理中断后，用相同素材和参数重跑即可续接已完成的分段。校对、翻译和提炼由当前 Agent 完成。
- **在线素材**受平台登录、地区和下载权限影响。YouTube 下载建议安装 Node.js 22+ 或 Deno 2.3+。已有本地媒体时，可以直接提供文件路径。
- **分享成品**前请确认原素材的授权范围。项目代码、模板和自制样例使用 [MIT 许可证](LICENSE)。
