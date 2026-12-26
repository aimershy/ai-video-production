# AI 视频制作与导演

| 分类 | 入口 | 用于 |
| --- | --- | --- |
| 创意需求 | [创意需求增强](https://github.com/aimershy/creative-intelligence) | 从模糊反馈、原稿和参考图提炼执行要求与验收条件 |
| 视频前期与剪辑 | [导演与剪辑](skills/ai-video-direction/SKILL.md) | 写分镜和运镜提示词、改表演、设计开场和声音剪点 |
| 视频制作 | [从脚本到成片](skills/ai-video-production/SKILL.md) | 设定图、多图参考、生成、复审、剪辑和导出 |
| 后期调色 | [达芬奇调色独立仓库](https://github.com/aimershy/davinci-resolve-color) | Log 还原、CST 节点图、局部光影、产品与肤色校正、混剪匹配 |
| 演示设计 | [PPT 制作独立仓库](https://github.com/aimershy/ai-ppt-production) | 商业演示、封面、案例、互动课件 |

## 按问题找教程

| 专题 | 新方法 | 原有方法 |
| --- | --- | --- |
| 电影运镜与对峙 | [六种运镜与单镜提示词](skills/ai-video-direction/references/camera-language.md#六种电影运镜)、[对峙的十种镜头语言](skills/ai-video-direction/references/camera-language.md#对峙的十种镜头语言) | [正反打与视线](skills/ai-video-direction/references/drama.md#对话与翻盘) |
| 开场剪辑 | [氛围片慢快慢](skills/ai-video-direction/references/openings.md#慢快慢开场)、[产品广告长短交替](skills/ai-video-direction/references/openings.md#长短镜头交替) | [重音与留白](skills/ai-video-direction/references/sound.md#骤停) |
| 人物与调度 | [五人三拍、静戏](skills/ai-video-direction/references/motion.md#多人调度) | [三人戏与连续站位](skills/ai-video-production/references/continuity-and-rhythm.md#分段生成时锁定站位) |
| 动作与运镜 | [速度参照与环境反馈](skills/ai-video-direction/references/motion.md#速度感) | [预备动作](skills/ai-video-production/references/continuity-and-rhythm.md#预备动作)、[跟拍](skills/ai-video-production/references/continuity-and-rhythm.md#斯坦尼康跟拍与多机位分镜) |
| 叙事分镜 | [对话翻盘](skills/ai-video-direction/references/drama.md#对话与翻盘)、[主角出场八镜](skills/ai-video-direction/references/drama.md#出场八镜) | [相邻镜头与蒙太奇](skills/ai-video-production/references/editing.md#从剧情到相邻两镜)、[遮挡转场](skills/ai-video-production/references/continuity-and-rhythm.md#遮挡转场) |
| 声音与节奏 | [音乐骤停](skills/ai-video-direction/references/sound.md#骤停)、[自然换曲](skills/ai-video-direction/references/sound.md#换曲) | [闪回快切音效](skills/ai-video-production/references/continuity-and-rhythm.md#空灵闪回的快切音效)、[动态字卡](skills/ai-video-production/references/continuity-and-rhythm.md#动态文字与图形的节奏) |

## 只做方案

将 `skills/ai-video-direction` 整个目录复制到宿主支持的技能目录。需要完整流程就把两个视频技能并排放置。创意需求增强可选，PPT 已单独维护。

> 帮我拆 12 秒谈判戏，盖章回执落桌时音乐骤停，静音也要能看出谁翻盘。只给镜头和声音时间表。

> 给这只螺纹杯杆的酒杯剪一个 15 秒开场。第 4 秒才看到完整杯型，重音落在亮相之前。用长短镜头交替，写清每一刀和声音进退。

## 制作成片

面向 AI Agent 的视频制作技能。输入脚本、剧情大纲和可选参考图，组织人物三视图、场景设定、分镜参考图、多图参考生视频、逐镜审核与返修，最后剪成 MP4。制作决策和视觉审核由执行此技能的 Agent 完成，仓库附带参考图管理、图像与视频 API 调用、断点续跑及剪辑脚本。

## 使用

将 `skills/ai-video-production` 复制到 Agent 支持的技能目录，或让能读取文件和运行命令的 Agent 打开 [SKILL.md](skills/ai-video-production/SKILL.md) 并执行。需要 Python 3.9+；导出视频需要 FFmpeg 和 ffprobe。宿主可以使用内置生成工具，也可以按 [API 接入说明](skills/ai-video-production/references/providers.md) 为图片和视频分别配置供应商、模型与环境变量。仓库自带火山方舟适配器，以及接入其他供应商的标准输入输出协议。

[Cloudflare 生图 + Magic Hour 图生视频：密钥配置与一镜测试](skills/ai-video-production/references/cloudflare-magichour.md)

**示例指令**

> 根据这段剧情制作一条 10 秒竖屏广告。图一是酒杯外观，保留杯杆螺纹；图二只参考窗边暖光；第三张图只作为最后一镜的构图参考。先审核分镜，再生成视频。音乐在双杯出现时卡点，交付完整 MP4。

[蒙太奇选镜、代码动效与多轨时间线导出](skills/ai-video-production/references/editing.md)
