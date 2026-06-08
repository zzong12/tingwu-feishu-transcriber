# 通义听悟 Tingwu 自动化指南（API 方式）

## 方式 A（推荐）：Hybrid API + OSS 上传

使用 `scripts/transcribe_api.py`，混合浏览器 JS + Python oss2。

**原理：** 通义听悟的认证依赖于浏览器 cookies（`cr_token`、`login_aliyunid` 等 HttpOnly cookies）。Python requests 无法完整携带这些 cookie，返回 `CMN.NotLogin`。因此 API 调用必须通过浏览器 `fetch()`。但 OSS 文件上传只需 STS 临时凭证，可以用 Python `oss2` SDK 高效完成。

**前提：** 浏览器必须先登录 https://tingwu.aliyun.com/，并用 `opencli browser yt7 bind` 绑定会话。

**临时目录：** 所有临时文件（音频、JSON、脑图、JS 脚本）存放在当前目录的 `.tingwu-feishu-transcriber/` 下。

### 工作流

```
1. generatePutLink (browser fetch)
   → 返回 STS 凭证 + transId + getLink (OSS 读 URL)

2. OSS 上传 (Python oss2 SDK)
   → 使用 STS 凭证直接上传到阿里云 OSS

3. syncPutLink (browser fetch)
   → 通知服务端上传完成

4. 轮询 getTransStatus (browser fetch)
   → 直到 status == 0 (success) 或 2 (fail)

5. getTransResult (browser fetch)
   → 获取逐字稿 JSON（含时间戳、说话人、文本）
```

### 状态码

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

## 方式 B：opencli browser（已弃用）

opencli 扩展 v1.0.17 的 `upload` 命令存在 bug：
- `SyntaxError: Identifier 'markerAttr' has already been declared`
- `{"code":-32000,"message":"Not allowed"}`（Chrome DevTools Protocol 限制）

且浏览器安全策略禁止程序化设置 `input.files`，无法绕过。推荐直接使用方式 A。

## API 端点汇总

| 端点 | 动作 | 说明 |
|------|------|------|
| `/api/trans/request?generatePutLink` | `generatePutLink` | 获取 OSS STS 凭证和预签名 URL |
| `/api/trans/request?syncPutLink` | `syncPutLink` | 通知服务端 OSS 上传完成 |
| `/api/trans/request?getTransStatus` | `getTransStatus` | 查询转写状态 |
| `/api/trans/getTransResult?` | `getTransResult` | 获取转写结果 JSON |
| `/api/trans/request?getTransList` | `getTransList` | 获取历史转写列表 |

## 注意事项

- 通义听悟支持格式：mp3/wav/m4a/wma/aac/ogg/amr/flac/aiff，单个最大 500MB
- 转写时长：15 分钟音频约 30 秒完成
- 浏览器 session 需要保持登录状态，`cr_token` 过期需重新登录
- 默认使用中文识别（`lang: "cn"`）
- API 不需要显式调用 `startTrans`，syncPutLink 成功后服务端自动开始转写
