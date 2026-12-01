# ComfyUI-Seedream

火山方舟 Doubao Seedream 图片生成节点：

- `ComfyUI-Seedream 5.0 Pro`
- `ComfyUI-Seedream 5.0 Flash`
- `ComfyUI-Seedream 5.5`
- `ComfyUI-Seedream Save Image`

## 配置

项目读取仓库根目录中的 **`config.local.json`**。填写火山方舟 API Key：

```json
{
  "api_key": "你的 API Key",
  "base_url": "https://ark.cn-beijing.volces.com/api/v3",
  "pro_model": "doubao-seedream-5-0-pro-260628",
  "flash_model": "doubao-seedream-5-0-flash-260915"
}
```

`config.local.json` 已被 `.gitignore` 忽略，API Key 不会被 Git 提交。配置在每次执行时读取；更新节点代码后需要重启 ComfyUI。

旧默认 Pro/Lite 模型 ID 会在读取配置时升级为当前 Pro/Flash；自定义接入点 ID 保留，`flash_model` 优先于旧 `lite_model` 配置。旧 Lite 节点保留用于已有工作流，单图请求使用 Flash。旧工作流须使用 `1K / 1.5K / 2K`，关闭 `sequential_mode` 和 `web_search`；建议直接替换为 Flash 节点。

## 节点说明

生成节点支持文生图和最多 10 张参考图生图，每次输出一张图片。Pro 侧重画质，Flash 侧重速度和成本。

当前 5.0 Pro、5.0 Flash 和 5.5 不支持旧 Lite 的组图或联网搜索参数。旧工作流开启这些功能时会在发送请求前提示修改，不会静默忽略。

生成节点均在后端固定关闭水印，前端不显示水印开关。

当前分辨率档位为 `1K`、`1.5K`、`2K`，默认 `2K`。旧 `3K / 4K` 档位已不适用于当前模型。后端也接受明确的 `WIDTHxHEIGHT`，像素范围由 API 校验。

Pro 和 Flash 默认使用 `standard` 提示词优化。此插件目前提供普通图片生成，未暴露官方 API 的图层拆分等额外能力。

完整操作步骤见 [中文使用教程](./docs/使用教程.md)。

可直接导入的工作流见 [examples](./examples/README.md)：

- [Seedream 5.0 Pro 文生图](./examples/01_seedream_5_pro_text_to_image.json)
- [Seedream 5.0 Flash 文生图](./examples/02_seedream_5_flash_text_to_image.json)

模型和参数依据：[官方 5.0 系列教程](https://www.volcengine.com/docs/ark/seedream-5-0-pro)。

保存节点接收 `IMAGE` 并默认保存到 ComfyUI 的 `output` 目录，文件名格式为：

```text
seedream_YYYYMMDD_HHMMSS_00001_.png
```

## 安装依赖

```powershell
D:\miniconda3\envs\comfyui\python.exe -m pip install -r requirements.txt
```
