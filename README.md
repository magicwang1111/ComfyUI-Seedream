# ComfyUI-Seedream

火山方舟 Doubao Seedream 5.0 图片生成节点：

- `ComfyUI-Seedream 5.0 Pro`
- `ComfyUI-Seedream 5.0 Lite`
- `ComfyUI-Seedream Save Image`

## 配置

项目按约定读取仓库根目录中的 **`config.loacal.json`**（保留 `loacal` 拼写）。填写火山方舟 API Key：

```json
{
  "api_key": "你的 API Key",
  "base_url": "https://ark.cn-beijing.volces.com/api/v3",
  "pro_model": "doubao-seedream-5-0-260128",
  "lite_model": "doubao-seedream-5-0-lite-260128"
}
```

`config.loacal.json` 已被 `.gitignore` 忽略，API Key 不会被 Git 提交。修改配置后重启 ComfyUI。

## 节点说明

两个生成节点都支持文生图；把一张或一批 ComfyUI `IMAGE` 接入可进行单图或多图参考生成。Pro 最多接收 10 张参考图，Lite 最多接收 14 张。

Lite 的 `sequential_mode=auto` 会启用组图，`max_images` 控制最多返回数量；`web_search` 开启联网搜索。Pro 按模型限制固定为单图输出。

两个生成节点均在后端固定关闭水印，前端不显示水印开关。

当前线上 API 的 Pro 与 Lite 分辨率档位均为 `2K`、`3K`、`4K`。节点发送请求时会自动转换为接口要求的 `2k`、`3k`、`4k`。

Pro 的提示词优化模式在后端固定为当前接口唯一接受的 `standard`，前端不显示无效的模式开关。

完整操作步骤见 [中文使用教程](./docs/使用教程.md)。

可直接导入的工作流见 [examples](./examples/README.md)：

- [Seedream 5.0 Pro 文生图](./examples/01_seedream_5_pro_text_to_image.json)
- [Seedream 5.0 Lite 组图](./examples/02_seedream_5_lite_group_images.json)

保存节点接收 `IMAGE` 并默认保存到 ComfyUI 的 `output` 目录，文件名格式为：

```text
seedream_YYYYMMDD_HHMMSS_00001_.png
```

## 安装依赖

```powershell
D:\miniconda3\envs\comfyui\python.exe -m pip install -r requirements.txt
```
