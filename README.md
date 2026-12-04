# Link to Canvas

给 Agent 一个 YouTube、B 站、播客或博客链接，得到一个可以离线打开的阅读画布。左边是可展开的脑图，右边可切换分点简介和连续全文。点主题就能回看原片、回听原声或找到文章段落。

## 在另一台电脑上使用

可以直接把这句话发给有终端和文件权限的 Agent：

> 安装 https://github.com/wayneLin0525/link-to-canvas ，按 README 检查运行环境，并把配套 Skill 安装到你支持的 skills 目录。然后用这个 Skill 处理我给的链接。

需要 Git、Python 3.11+ 和 uv 或 pip。视频和播客默认使用本机 CPU 的多语 Whisper small，首次使用会下载模型。包包含 FFmpeg 运行时，系统安装的 FFmpeg 优先。YouTube 建议安装 Node.js 22+ 或 Deno 2.3+，平台提取器更新后可升级重装。文字编辑和翻译由当前 Agent 完成，无需另外提供模型服务密钥。

```bash
uv tool install --python 3.13 'git+https://github.com/wayneLin0525/link-to-canvas.git'
link-to-canvas doctor
link-to-canvas install-skill --dir ~/.agents/skills
```

最后一行是支持该目录的客户端的示例。如果客户端读取其他目录，把 `--dir` 换为对应的 skills 父目录；也可以从仓库直接复制整个 `skills/link-to-canvas/`。安装后按客户端的机制重新发现 Skill，必要时新开一个会话。若找不到命令，用 `uv tool update-shell` 后重新打开终端。没有 uv 的用户可在独立 Python 虚拟环境内用 `python -m pip install "git+https://github.com/wayneLin0525/link-to-canvas.git"`。

以后每次只需说：

> 用 link-to-canvas 处理这个链接：〈链接〉。

## 运行过程

1. CLI 下载素材、提取文章或识别原声。YouTube/B 站通过 yt-dlp 处理；B 站指定分 P 时保留完整链接。单集页支持 HTML 音视频标签或公开音频元数据；RSS 多集时用 `--episode` 指定唯一的标题片段。动态页面若无法识别可使用音频直链、本地文件或 RSS。
2. CLI 返回 `needs_review` 和底稿路径。Agent 按 Skill 校对、翻译、整理自然章节并撰写简介和脑图。单独在终端运行时，这一步由操作者或另一个 Agent 完成。语音模型本身不负责生成简介。
3. CLI 检查编辑结果并生成成品。原媒体保存在同一项目目录；默认输出根目录是用户主目录下的 `LinkToCanvas/`。`.link-to-canvas/` 保存续跑检查点和可编辑稿。文章输出 `原文.md`，音视频输出 `逐字稿.md`，两者都输出 `内容脑图.xmind`。音视频画布名为 `节目阅读画布.html`，文章画布名为 `阅读画布.html`。

```bash
link-to-canvas run 'https://www.bilibili.com/video/视频ID/?p=2'
link-to-canvas run '播客RSS地址' --episode '单集标题片段'
link-to-canvas run './recording.m4a' --language en --output './results'
link-to-canvas finish 'run 返回的 job 路径'
```

重跑原命令会跳过已经完成的获取与识别步骤。若已交付后需要重新编辑，请先把旧成品目录改名备份，再修改底稿并运行 finish。自动字幕作为校对依据，识别过但尚未经编辑的底稿保留在工作目录。没有清晰口播或无法取得原声时会报告原因。离线媒体可传 `--model` 指定预下载的 CTranslate2 Whisper 模型目录。自有 CUDA 环境可选择 `--device cuda`。交付内容及原始素材留在使用者本机，分发时应考虑素材的授权范围。

## 快速验收

仓库自带一篇原创文章和它的编辑样例，可直接跑通全文、XMind 和画布。克隆本仓库后，在仓库根目录，可将下面的话发给 Agent：

> 请运行 `link-to-canvas run examples/mint.html`。保留生成的 edit.json 的 title、sections 和 units，把 examples/mint-review.json 的字段合并进去，再用返回的 job 路径运行 finish。打开画布，点第二个叶子节点，检查是否定位到「数新叶」。

运行自动测试用 `python -m unittest discover -s tests -v`（先安装本项目）。人工验收可使用自己的短英文口播，检查原文和中译、脑图节点跳转及播放器，再用实际长素材验证续跑。第一版的编辑接口见 [SKILL.md](skills/link-to-canvas/SKILL.md) 和 [底稿说明](skills/link-to-canvas/references/editorial.md)。

首版实测环境为 macOS Apple Silicon、Python 3.13 和 Chromium。已验证英文视频和播客的本地播放、节点跳转、中英对应，以及 20 分钟自制录音中断后的分段恢复。网页或平台对登录、地区和下载的限制会影响具体链接。

## 许可证

本仓库的程序、画布模板与自制例子使用 MIT 许可证。第三方工具、模型和使用者提供的素材各自沿用其许可证。
