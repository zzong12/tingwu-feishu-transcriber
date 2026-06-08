# tingwu-feishu-transcriber

将 YouTube / B 站视频下载后通过通义听悟 API 转写，再将逐字稿 + 脑图自动创建为飞书文档。

## 工作流程

```
视频 URL → 下载音频 → 通义听悟转写 → (可选) Agent 生成脑图 → 创建飞书文档
```

## 快速开始

```bash
# 一键运行
python scripts/run_workflow.py <视频URL>

# 或分步执行
python scripts/download_audio.py <URL> -o .tingwu-feishu-transcriber
python scripts/transcribe_api.py .tingwu-feishu-transcriber/audio.mp3 --json .tingwu-feishu-transcriber/transcript.json
python scripts/push_to_feishu.py --json .tingwu-feishu-transcriber/transcript.json --title "标题" --url "视频链接"
```

## 功能

- **多平台支持**：YouTube、Bilibili 视频链接
- **自动转写**：通过通义听悟 API 转写，支持说话人识别
- **AI 脑图**：可选由 Agent 分析逐字稿生成 Mermaid 脑图
- **飞书文档化**：自动创建结构化的飞书文档（视频链接 → 脑图 → 全文逐字稿）

## 依赖

| 工具 | 用途 | 安装 |
|------|------|------|
| `yt-dlp` | 音频下载 | `brew install yt-dlp` |
| `ffprobe` | 音频时长 | `brew install ffmpeg` |
| `lark-cli` | 飞书文档 | `npm i -g lark-cli` |
| `oss2` | OSS 上传 | `pip install oss2` |
| `opencli` | 浏览器 JS (可选) | `npm i -g @opencode/cli` |

## 前提条件

1. 在 Chrome 中登录 [通义听悟](https://tingwu.aliyun.com/)
2. 绑定浏览器会话：`opencli browser yt7 bind`
3. 飞书登录：`lark-cli auth login --domain docs,drive`

## 项目结构

```
├── scripts/
│   ├── run_workflow.py      # 一键工作流
│   ├── download_audio.py    # 视频音频下载
│   ├── transcribe_api.py    # 通义听悟转写
│   ├── push_to_feishu.py    # 飞书文档推送
│   ├── check_env.py         # 环境检查
│   └── upload_tingwu.py     # 文件上传工具
├── references/
│   └── tingwu-workflow.md   # 通义听悟接口参考
└── SKILL.md                 # opencode skill 定义
```
