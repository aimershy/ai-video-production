# 生成与参考图

要使用 Cloudflare Workers AI 和 Magic Hour，请选用 assets/providers.cloudflare-magichour.json，按[双 API 测试步骤](cloudflare-magichour.md)运行。本页下方的方舟示例继续使用 assets/providers.example.json。

需要 Python 3.9+。以下命令从技能目录运行。project 是素材与任务输出目录。request、config 和输入图片路径相对当前工作目录。使用本地 UTF-8 JSON 文件；密钥放在配置指定的环境变量中。宿主可直接使用自己的生成工具，内置工具需支持所需参考图输入及输出落盘。

```sh
python scripts/media.py --project project add-ref cup-front cup.jpg --scope prop:cup --note "保留杯口轮廓和红白螺纹"
python scripts/media.py --project project add-ref room room.png --scope scene:interior --note "取窗户朝向与暖金侧光"
python scripts/media.py --project project generate shot01.json --config providers.local.json --wait
```

从 assets/providers.example.json 复制配置，分别填入账号已开通的图像、视频模型 ID。使用相同方舟 API 协议时，只需换对应的 model 和 options。模型能力决定输入数量、分辨率与时长。参考图会按内容哈希复制，修改绑定后用新的任务 ID 保留旧版。

分镜请求 shot01.json：

```json
{"id":"s01-frame-v1","kind":"image","prompt":"窗边单只酒杯，竖构图，杯杆完整入画。","refs":[{"id":"cup-front"},{"id":"room"}]}
```

将通过审核的输出重新 add-ref 为 s01-layout，scope 填 shot:s01，note 指明“只取桌窗位置和光向”。选支持多图参考的方舟视频模型，按本镜需要同时绑定产品和分镜：

```json
{"id":"s01-motion-v1","kind":"video","prompt":"镜头缓慢推近，酒杯静止，杯壁反光随视角轻微移动。","refs":[{"id":"cup-front","role":"reference_image"},{"id":"s01-layout","role":"reference_image"}],"options":{"duration":5,"ratio":"9:16"}}
```

每次 generate 创建或恢复一个任务。带 --wait 会轮询至完成。命令中断后使用相同请求恢复 pending 任务。输出在 project/jobs/任务ID/。submitting 表示服务端是否受理尚不明确，先核对供应商任务记录，确认接受后可将 state.json 设为 pending 并填 task_id；确认未受理可用新版本重试。若进程异常退出留下 running.lock，仅在确认该任务无进程运行时移除锁。更换模型或参考图后使用新 ID。

## 对接其他供应商

仅替换 image 或 video 一项即可，例如：

```json
{"driver":"command","model":"your-model-id","command":["python","/absolute/path/to/your_adapter.py"],"extension":".png","options":{}}
```

command 是使用者信任的可执行程序参数数组。脚本通过标准输入读一条 JSON，通过标准输出回一条 JSON，日志写标准错误。输入含 action（submit 或 poll）、model、options、job、绝对输出路径 output、task_id。job 中 refs 已展开为含 id、role、file、note、scope、sha256 的记录；适配器负责上传图片、合并 job.options 覆盖默认值、调用所选 SDK、处理模型功能差异。每个密钥由适配器从环境变量读取。output 必须使用约定的图像格式，视频输出 MP4。

| 情况 | 返回 |
| --- | --- |
| 已把媒体文件写到 output | `{"status":"done"}` |
| 已提交或仍在运行 | `{"status":"pending","task_id":"供应商任务号"}` |
| 任务终止 | `{"status":"failed","reason":"说明"}` |

poll 必须查询原任务。网络异常退出时保留任务号供后续查询。审核可由宿主执行，无需额外生成适配器。无法获取真实参考图或无法读取产物时，向调用方返回具体缺失项。

[方舟图片生成](https://docs.volcengine.com/docs/ark/image-generation-tutorial) · [方舟视频生成](https://docs.volcengine.com/docs/ark/create-video-generation-task-api)
