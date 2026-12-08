# AI Video Production

面向 AI Agent 的视频制作技能。输入脚本、剧情大纲和可选参考图，组织人物三视图、场景设定、分镜参考图、多图参考生视频、逐镜审核与返修，最后剪成 MP4。制作决策和视觉审核由执行此技能的 Agent 完成，仓库附带参考图管理、图像与视频 API 调用、断点续跑及剪辑脚本。

## 使用

将 `skills/ai-video-production` 复制到 Agent 支持的技能目录，或让能读取文件和运行命令的 Agent 打开 [SKILL.md](skills/ai-video-production/SKILL.md) 并执行。需要 Python 3.9+；导出视频需要 FFmpeg 和 ffprobe。宿主可以使用内置生成工具，也可以按 [API 接入说明](skills/ai-video-production/references/providers.md) 为图片和视频分别配置供应商、模型与环境变量。仓库自带火山方舟适配器，以及接入其他供应商的标准输入输出协议。

[Cloudflare 生图 + Magic Hour 图生视频：密钥配置与一镜测试](skills/ai-video-production/references/cloudflare-magichour.md)

**示例指令**

> 根据这段剧情制作一条 10 秒竖屏广告。图一是酒杯外观，保留杯杆螺纹；图二只参考窗边暖光；第三张图只作为最后一镜的构图参考。先审核分镜，再生成视频。音乐在双杯出现时卡点，交付完整 MP4。

[蒙太奇选镜、代码动效与多轨时间线导出](skills/ai-video-production/references/editing.md)
