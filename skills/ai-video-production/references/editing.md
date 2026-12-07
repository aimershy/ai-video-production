# 执行剪辑

安装 FFmpeg 和 ffprobe，确保二者可以在终端运行。在项目中写 edit.json，所有素材路径相对该文件。镜头可以重复使用，in、out 使用源片段时间，单位为秒。按实际素材修改下例。

```json
{
  "size": [1080, 1920],
  "fps": 24,
  "shots": [
    {"file": "jobs/s01-motion-v1/result.mp4", "in": 0.25, "out": 2.25, "audio": false},
    {"file": "jobs/s02-motion-v2/result.mp4", "in": 0.5, "out": 3.5, "audio": true}
  ],
  "music": {"file": "audio/music.wav", "start": 1.2, "gain": 0.25}
}
```

```sh
python scripts/render.py project/edit.json project/final.mp4
```

省略 music 可仅保留原声。audio 为 false 或原片无音轨时该段补静音。脚本以选定尺寸、帧率和立体声规格统一各镜头，以硬切拼接，叠加选定音乐，输出 H.264/AAC。不同宽高比采用等比缩放、补边。若需满屏裁切、字幕、声效或特殊转场，由 Agent 先用 FFmpeg 处理对应片段或在合成后执行所需滤镜，再复核成片。
