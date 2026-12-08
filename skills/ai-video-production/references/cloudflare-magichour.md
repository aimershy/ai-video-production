# 用 Cloudflare 生图，用 Magic Hour 把分镜转成视频

从技能目录 `skills/ai-video-production` 执行以下命令。配置在 `assets/providers.cloudflare-magichour.json`，两个模型可以独立更换。Cloudflare 图像适配器使用 Pillow 处理图片。图像输出为 PNG，默认 576×1024。视频示例使用支持多图参考的 minimax-h3，5 秒、480p、9:16，实际可用性以账号等级和余额为准。

## 准备账号

在 Cloudflare 控制台复制 Account ID，创建可调用 Workers AI 的 API Token。在 Magic Hour 开发者控制台创建 API Key，查看套餐与可用积分。将三项放入运行 Agent 的进程环境。已有环境变量的可以跳过设置步骤。

[Cloudflare REST 入门](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) · [Magic Hour API 密钥](https://magichour.ai/developer)

PowerShell 示例。以下密钥输入会隐藏，变量只在当前终端及其启动的子进程生效：

```powershell
$env:CLOUDFLARE_ACCOUNT_ID = Read-Host 'Cloudflare Account ID'
$env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Workers AI token' -AsSecureString)).Password
$env:MAGIC_HOUR_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Magic Hour API key' -AsSecureString)).Password
python -m pip install Pillow
```

如需先核对 Magic Hour 余额和套餐，可执行只读请求：

```powershell
Invoke-RestMethod 'https://api.magichour.ai/v1/account' -Headers @{Authorization = "Bearer $env:MAGIC_HOUR_API_KEY"}
```

## 测一个完整镜头

将演示用产品参考图放在当前目录，命名为 cup.jpg。以下命令将其注册为产品参考，生成分镜，把审核后的图注册为光线与环境参考，与原产品图一同上传，再生成短片。示例请求在 assets 目录，可以复制后编辑。

```powershell
$config = 'assets/providers.cloudflare-magichour.json'
python scripts/media.py --project project add-ref cup cup.jpg --scope prop:cup --note '保留杯口比例和杯杆螺纹'
python scripts/media.py --project project generate assets/cf-frame.example.json --config $config
```

查看 project/jobs/cup-look-v1/result.png，通过分镜审核后执行：

```powershell
python scripts/media.py --project project add-ref cup-light project/jobs/cup-look-v1/result.png --scope shot:cup --note '只取窗的位置与暖金侧光，机位按视频脚本选择'
python scripts/media.py --project project generate assets/mh-motion.example.json --config $config --wait
```

成片段在 `project/jobs/cup-motion-v2/result.mp4`。省略 --wait 可以只提交任务，再运行同一请求恢复查询。连接中断时保留任务号，状态恢复规则见 [调用说明](providers.md)。

- 图片支持纯文本、1–4 张参考图，以及 width、height、guidance、seed。程序按绑定顺序把参考图制成最长边 511 像素的 PNG 副本，并把对应说明加入提示词。
- 视频通过 `POST /v1/text-to-video` 的 references 数组提交。脚本为每张图片分配名称，并在提示词写入对应的用途。options 可设置 duration、resolution、aspect_ratio、audio。示例中的两张图分别约束杯子结构和环境。更换模型或素材后使用新的任务 ID。
- LTX-2.5 只适用于其他生成模式。选用支持图片参考的具体模型，例如 minimax-h3 或 seedance-2.0，同时核对账户可用性和计费。已有明确指定 first_frame 的旧任务沿用原配置和请求。
- 使用免费额度前请核对账户余额。生成会按账户权益计量，已付费账号可能产生费用。

[Cloudflare 模型输入](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/) · [Magic Hour 命名参考图 API](https://docs.magichour.ai/api-reference/video-projects/text-to-video)
