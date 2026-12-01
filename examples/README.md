# 示例工作流

- `01_seedream_5_pro_text_to_image.json`：Seedream 5.0 Pro 文生图，生成后用 Seedream 保存节点自动保存。
- `02_seedream_5_flash_text_to_image.json`：Seedream 5.0 Flash 文生图并自动保存。

使用前请先填写仓库根目录中的 `config.local.json`，然后重启 ComfyUI。把 JSON 文件拖入 ComfyUI 页面即可导入。

两个示例都生成单图并关闭水印，支持 `1K / 1.5K / 2K`。运行工作流会调用火山方舟付费 API，请先检查提示词和分辨率。
