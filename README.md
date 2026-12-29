# 映序 · AI 视频工作台 V1.0

面向 Windows 11 的单机中文工作台。使用 Python 3.12/3.13、FastAPI、SQLite、原生网页和 FFmpeg。无需账号或付费 API。当前提供提示词管理与自动剪辑，尚未接入生成模型。

## 安装与启动

1. 安装 Python 3.12 或 3.13（勾选加入 PATH）及含 libx264、libass 的 FFmpeg。使用显卡需支持 h264_nvenc 的版本及匹配的 NVIDIA 驱动。
2. 将源码解压到空目录 `D:\AI视频工作台`。也可在终端执行以下命令，目标目录须为空或尚不存在。

   ```bat
   git clone -b main https://github.com/rogerhuang12245-cyber/ai-video-workstation.git "D:\AI视频工作台"
   ```

3. 双击 install.bat，首次安装需联网下载 Python 依赖。之后双击 start.bat，在浏览器打开 http://127.0.0.1:8765/ 。使用时保留终端，退出时按 Ctrl+C。
4. 在「工作台设置」中保留 ffmpeg 或填写实际完整路径（例如 D:\工具\ffmpeg\bin\ffmpeg.exe）。选择 CPU 或 NVIDIA NVENC，点击「检测并保存」。若显卡检测失败，更新驱动或选 CPU。字幕需要 subtitles 滤镜及微软雅黑字体。

## 制作第一条视频

- 在项目总览新建项目，填写脚本，手动更新制作状态并保存。提示词库按视频类型归类，可复制到自己的创作工具。
- 逐类导入本地可信文件，可同类多选。图片支持 PNG/JPEG/WebP/BMP，视频支持 MP4/MOV/MKV/WebM/AVI，配音和音乐支持 WAV/MP3/M4A/AAC/FLAC/OGG。实际解码取决于 FFmpeg。
- 添加分镜，填写唯一正整数编号、画面描述、旁白和时长（0.2 至 3600 秒，步长 0.1 秒）。选择画面，可选配音。保存后按编号排序。导入、移除素材和输出会自动保存项目。
- 选择可选的全片音乐，点击合成。输出横屏 720p、30 fps、H.264/AAC。画面等比补黑边，短画面循环，原声静音。旁白烧录为字幕，配音过长截断、过短补静音，音乐循环并缩至 15%。处理期间不要关闭页面。大项目会占用额外磁盘和浏览器内存，建议先试短片。
- 选择导出剪映素材包，解压 ZIP。在剪映专业版新建工程，按剪辑说明导入素材、排列轨道并导入 SRT。这是手动导入包，非剪映原生草稿。没有旁白时字幕文件为空。
- 成片和压缩包会下载到浏览器下载目录。工作台目录下 data 保存 studio.db、素材副本和输出副本。退出后备份整个 data。移除记录不会清理磁盘文件，也不会改动导入来源。可在启动前用 STUDIO_DATA 指定其他本地目录。单用户使用，请勿暴露到公网或同时在多页编辑同一项目。

## 开发与测试

在仓库根目录运行以下命令，Windows 可将 python 换成 .venv\Scripts\python.exe。

```sh
python -m pip install -r requirements.txt
python db.py
python -m unittest discover -s tests -v
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

测试需要 PATH 中的 ffmpeg 和 ffprobe，使用临时目录。访问 /api 应返回 projects、assets、prompts 和 settings。

## 后续扩展

providers.py 定义视频、语音、数字人三种协议。可按镜头将提示词和时长交给视频适配器，旁白交给语音适配器，再将授权肖像与语音交给数字人适配器。建议由后台任务队列串行执行 GPU 作业，加入取消、失败重试与费用确认，输出本地文件后复用素材导入和分镜绑定。凭据仅从系统密钥库或环境变量读取。
