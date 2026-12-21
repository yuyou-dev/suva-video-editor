# 第三方软件和来源

SUVA Video Editor 的限制许可仅覆盖授权人有权许可的部分。第三方的使用、修改和分发条件由各组件自己的许可决定。仓库仅记录下载地址和校验值，安装时直接向上游获取依赖。不要把安装好的项目或测试目录作为发布物。

| 组件 | 来源与用途 |
| --- | --- |
| CPython 3.12.16 | [python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) 的独立运行环境，保留内附许可文件。参见 [Python 许可](https://docs.python.org/3/license.html)。 |
| NumPy 2.2.6 | [PyPI wheel](https://pypi.org/project/numpy/2.2.6/) 用于网格、光照和音频运算，保留原包及随附数值计算库的许可声明。 |
| Pillow 13.0.0 | [PyPI wheel](https://pypi.org/project/pillow/13.0.0/) 绘制文字和图形，保留 wheel 内许可声明。 |
| FFmpeg 7.1 | 从 [imageio-ffmpeg 0.6.0](https://pypi.org/project/imageio-ffmpeg/0.6.0/) 获取独立可执行程序，通过子进程进行编码和解码。包含 libx264 的构建按其自身 GPL 条款处理。参见 [FFmpeg 许可](https://ffmpeg.org/legal.html)、[源码](https://ffmpeg.org/download.html) 和各构建自身的 -L 与 -buildconf 输出。封装库的许可不代替编码器许可。 |
| Noto Sans SC | [Google Fonts](https://github.com/google/fonts/tree/a85815a42757630ce188fdad368c2dfc444d4773/ofl/notosanssc) 可变字体，使用 SIL Open Font License 1.1。安装时在字体旁保存原始 OFL.txt。 |
| 导演台 | 从课程方指定的 VideoCreator 的 desk/ui 中抽离和适配 index.html、style.css、app.js。原项目权利人保留相应权利，界面与图标的使用须遵守适用许可。 |

依赖文件的确切 URL 和 SHA-256 见仓库 dependencies.json。运行时放在项目内 .suva- 开头的目录。测试用的 Node、Playwright、独立 ffprobe、系统测试片和开发记录不随工具安装。
