---
name: tingwu-feishu-transcriber
description: "将 YouTube / B 站视频下载后通过通义听悟 API 转写，再将逐字稿+脑图自动创建为飞书文档。当用户需要视频转录、下载视频并转文字、音视频转写、通义听悟转写、飞书文档化场景时使用。支持 youtube.com, youtu.be, bilibili.com, b23.tv 链接。"
metadata:
  requires:
    bins: ["yt-dlp", "lark-cli", "ffprobe"]
    pips: ["oss2"]
  optional_bins: ["opencli", "ffmpeg"]
---

# tingwu-feishu-transcriber：通义听悟转写 → 飞书文档

## 工作流

```
用户给出视频URL
    │
    ▼
Step 1: 下载音频 (scripts/download_audio.py 或 yt-dlp)
    │
    ▼
Step 2: 通义听悟转写 (scripts/transcribe_api.py)
    │   • generatePutLink → 获取 STS 凭证
    │   • Python oss2 SDK 上传到 OSS
    │   • syncPutLink → 通知服务端
    │   • 轮询 getTransStatus 直到完成
    │   • getTransResult → 获取逐字稿 JSON
    │
    ▼
Step 2.5: Agent 分析逐字稿 → 生成脑图 (可选)
    │   • 读取逐字稿全文
    │   • 用分析 prompt 提取核心主题、子主题
    │   • 生成 Mermaid mindmap 文本 → 保存到 .txt 文件
    │
    ▼
Step 3: 创建飞书文档 (scripts/push_to_feishu.py)
    │   • lark-cli docs +create (v2 XML)
    │   • 文档结构：视频链接 → 脑图 → 全文逐字稿(code block)
    │   • ⚠️ 逐字稿只出现一次，全部放在 <pre><code> 中（方便复制）
    │   • ⚠️ 代码块内按 。！？ 换行（不要不分行）
    │   • ⚠️ 不要额外再放一遍"按说话人分段"（内容重复）
    │   • 长文本自动分块 append
    │
    ▼
    Feishu Doc URL
```

## 一键运行

```bash
python scripts/run_workflow.py <视频URL>
```

## 分步运行

```bash
# 1. 下载音频
python scripts/download_audio.py <URL> -o .tingwu-feishu-transcriber

# 2. 转写并保存 JSON
python scripts/transcribe_api.py .tingwu-feishu-transcriber/audio.mp3 \
  --json .tingwu-feishu-transcriber/transcript.json \
  --verbose

# 3. (可选) Agent 分析逐字稿 → 生成脑图
#    读取 transcript.json 中的全文 → Agent 分析 → 生成 Mermaid mindmap → 保存到文件
#    Agent 会分析视频内容的核心主题和结构，生成类似格式：
#    mindmap
#      root((视频标题))
#        主题1
#          子主题1.1
#          子主题1.2
#        主题2
#        ...

# 4. 推送到飞书文档 (含视频链接、脑图、逐字稿)
python scripts/push_to_feishu.py \
  --json .tingwu-feishu-transcriber/transcript.json \
  --title "视频标题" \
  --url "https://..." \
  --mindmap-file .tingwu-feishu-transcriber/mindmap.txt
```

## 核心脚本

### scripts/transcribe_api.py

混合架构：浏览器 JS + Python oss2。

```
浏览器 JS (fetch with cookies)         Python (oss2 SDK)
  ├─ generatePutLink ──────────────→    │
  │   返回 STS + transId + getLink      │
  │                                     ├─ OSS upload (STS auth)
  │                                     │
  ├─ syncPutLink ←────────────────────  │
  │   通知服务端上传完成                  │
  ├─ getTransStatus (轮询)              │
  │   直到 status==0 (成功) / 2 (失败)   │
  ├─ getTransResult                     │
  │   获取逐字稿 JSON                    │
```

**为什么不能用纯 Python requests？** 通义听悟的 API 需要大量 cookies（含 HttpOnly 的 `cr_token`、`login_aliyunid` 等），Python requests 无法完整携带，返回 `CMN.NotLogin`。必须通过浏览器 `fetch()` 发送请求以携带完整的认证信息。

**前提条件：** 浏览器必须先登录通义听悟 (https://tingwu.aliyun.com)，并用 `opencli browser <SESSION> bind` 绑定会话。

### scripts/push_to_feishu.py

使用 `lark-cli docs +create --api-version v2` 以 XML 格式创建文档。长文本自动分段，每段约 8000 字符。

**参数：**
- `--json` — 转写结果 JSON 文件
- `--title` — 文档标题（不含"转写"后缀，脚本自动拼接 `{title} - 逐字稿转写`）
- `--url` — 原始视频 URL（文档顶部显示为链接）
- `--mindmap-file` — Mermaid mindmap 文本文件（嵌入为 `<whiteboard type="mermaid">`）

**文档结构（仅此一份，勿加重复段落）：**
```
<title>{title} - 逐字稿转写</title>
<p>视频来源：<a href="URL">URL</a></p>                   ← --url
<p>时长: ... | 字数: ...</p>
<p><b>内容脑图</b></p>
<whiteboard type="mermaid">mindmap...                    ← --mindmap-file
<p><b>全文逐字稿</b></p>
<pre><code>{全文文本}</code></pre>                          ← ⚠️ 唯一全文，按。！？换行
```

**硬性规则（踩坑总结，不得违反）：**
1. **逐字稿全文只在 `<pre><code>` 中出现一次**。不要额外用 `<p>` 段落重复同一段文本，不要加"按说话人分段"等重复内容的区块。
2. **代码块内必须有换行**。用 `re.sub(r'([。！？])', r'\1\n', full_text)` 在句末换行，否则几千字连成一行无法阅读。
3. **标题格式严格为 `{title} - 逐字稿转写`**，不要用 `[转写] {title}` 等其他格式。
4. **脑图由 Agent 分析产生**，不要用脚本自动生成。分析 prompt 要求提取核心主题和子主题，输出 Mermaid mindmap 格式保存到 `{stem}_mindmap.txt`，`run_workflow.py` 会自动检测并传入。

## 技术细节

### 通义听悟 API

| 端点 | 动作 | 说明 |
|------|------|------|
| `/api/trans/request?generatePutLink` | `generatePutLink` | 获取 OSS STS 凭证和预签名 URL |
| `/api/trans/request?syncPutLink` | `syncPutLink` | 通知服务端 OSS 上传完成 |
| `/api/trans/request?getTransStatus` | `getTransStatus` | 查询转写状态 |
| `/api/trans/getTransResult?` | `getTransResult` | 获取转写结果 JSON |
| `/api/trans/request?getTransList` | `getTransList` | 获取历史转写列表 |

### OSS 上传

凭证结构：
```json
{
  "accessKeyId": "STS.NZ...",
  "accessKeySecret": "59uJ...",
  "securityToken": "CAISiw...",
  "endpoint": "https://oss-cn-shanghai.aliyuncs.com",
  "bucket": "prod-new-tingwu-saas-common-shanghai",
  "fileKey": "tingwu/prod/file_trans_original/2026/06/08/.../file.mp3"
}
```

Python oss2 SDK 上传：
```python
auth = oss2.StsAuth(ak_id, ak_secret, token)
bucket = oss2.Bucket(auth, endpoint, bucket)
bucket.put_object(file_key, file_stream)
```

### 状态码 (TransFileStatus)

| 值 | 含义 |
|---|------|
| 0 | trans-success |
| 1 | transing |
| 2 | trans-fail |
| 3 | upload-success |
| 4 | upload-waiting |
| 5 | uploading |
| 100 | upload-fail |

### 转写结果结构

```json
{
  "pg": [{
    "pi": "时间戳",
    "sc": [{
      "bt": 0,       // begin time (ms)
      "et": 429,     // end time (ms)
      "id": 10,
      "si": 1,       // speaker ID
      "tc": "GPT"    // text content
    }]
  }]
}
```

### lark-cli 文档操作

```bash
# 创建文档（XML 格式）
lark-cli docs +create --api-version v2 \
  --title "文档标题" \
  --content '<title>标题</title><p>内容</p>'

# 追加内容
lark-cli docs +update --api-version v2 \
  --doc <token或URL> --command append \
  --content '<p>新内容</p>'
```

## 前提条件与环境检查

### 自动检查

运行任意脚本前，可先用 `check_env.py` 确认环境完整：

```bash
python scripts/check_env.py
```

输出示例：
```
Checking tingwu-feishu-transcriber environment...

 Binaries (required):
  ✓ yt-dlp         audio download from YouTube/Bilibili
      /opt/homebrew/bin/yt-dlp
  ✓ ffprobe        get audio duration metadata
      /opt/homebrew/bin/ffprobe
  ✓ lark-cli       create and update Feishu docs
      /opt/homebrew/bin/lark-cli

 Binaries (optional):
  ✓ ffmpeg         audio re-encoding
      /opt/homebrew/bin/ffmpeg
  ✓ opencli        browser JS eval for Tingwu API auth
      /opt/homebrew/bin/opencli

 Python packages:
  ✓ oss2           Aliyun OSS SDK

 Browser session:
  ✓ browser yt7    Tingwu login session (bound and alive)
```

`run_workflow.py` 会自动在开头执行环境检查，也可用 `--skip-env-check` 跳过。

### 依赖清单

| 工具 | 必须 | 用途 | 安装命令 |
|------|------|------|---------|
| `yt-dlp` | ✅ | 视频/音频下载 | `brew install yt-dlp` |
| `ffprobe` | ✅ | 获取音频时长 | `brew install ffmpeg` (自带) |
| `lark-cli` | ✅ | 飞书文档创建/更新 | `npm i -g lark-cli` |
| `oss2` (pip) | ✅ | OSS STS 文件上传 | `pip install oss2` |
| `opencli` | ❌ | 浏览器 JS eval（API 认证） | `npm i -g @opencode/cli` |
| `ffmpeg` | ❌ | 音频重编码（大部分文件不需要） | `brew install ffmpeg` |
| Chrome | ❌ | 通义听悟登录态 | 日常浏览器 |

### 浏览器 Session（最重要）

通义听悟 API 认证依赖浏览器 cookies。操作前必须：
1. 在 Chrome 中登录 https://tingwu.aliyun.com/
2. 执行 `opencli browser yt7 bind` 绑定 session
3. 之后脚本通过 `opencli browser yt7 eval` 调用 API

Session 名固定为 `yt7`（配置在 `transcribe_api.py` 中），绑定一次后持续可用直至登出。

### 所需权限

| 操作 | 所需 scope |
|------|-----------|
| lark-cli docs +create | `docx:document:create` |
| lark-cli docs +update | `docx:document:update` |

登录：`lark-cli auth login --domain docs,drive`

## 测试结果

| 步骤 | 状态 | 说明 |
|------|------|------|
| 下载 | ✅ | yt-dlp 正常下载 B站/YouTube |
| 转写 | ✅ | 通义听悟 API 混合架构，15 分钟音频转写约 30 秒完成，准确率优秀 |
| 飞书文档 | ✅ | 自动创建，格式化正确：标题→视频链接→脑图→code block 全文 |

## 既往踩坑（内化规则，以后不得再犯）

### push_to_feishu.py 相关

| 错误 | 修复 |
|------|------|
| 全文同时出现在 `<p>` 分段和 `<pre><code>` 中，同一份文本重复两遍 | 只保留 `<pre><code>`，删掉"按说话人分段"全部代码 |
| 代码块内容数千字无换行，用户无法阅读 | `re.sub(r'([。！？])', r'\1\n', full_text)` 按句换行 |
| 标题格式用了 `[转写] {title}` | 统一改为 `{title} - 逐字稿转写` |
| 导入了 `extract_sentences`、`group_sentences` 但没用 | 清理无用 import |

### 通义听悟 API 相关

| 错误 | 修复 |
|------|------|
| 用 Python `requests` 直接调 API，返回 "Not Login" | 必须通过浏览器 `fetch()` 携带 cookies |
| 缺少 `startTrans` 步骤 | 不需要，`syncPutLink` 成功后服务端自动开始转写 |
| B站 MP3 (Bilibili XCoder) 担心不兼容 | 实测完全兼容，无需 re-encode |

## 已知问题

- `opencli browser upload` 命令在扩展 v1.0.17 有 bug（file input 设置被 CDP 拒绝）
- 通义听悟 API 需要浏览器 cookies，无法用纯 Python requests
- 浏览器会话需保持登录状态，`cr_token` 过期后需重新登录
