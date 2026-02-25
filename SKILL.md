---
name: openclaw-trace
version: 1.0.0
description: OpenClaw Session 调用链可视化工具 - 从 session history 解析并展示 LLM 请求、Tool 调用链、Thinking 过程
metadata:
  {
    "openclaw": {
      "emoji": "🔍",
      "requires": { "python": ">=3.9" },
      "install": []
    }
  }
---

# 🔍 OpenClaw Trace Viewer

解析并可视化 OpenClaw 的 Session 调用链，支持展示 LLM 请求、Tool 调用、Thinking 过程、费用统计等。

## 功能特性

- 📜 **调用流程** - 清晰展示 User → Thinking → Tool Call → Result → Response
- 🔧 **工具统计** - 卡片展示各工具调用次数
- 💰 **费用分析** - Token/费用分布图表
- 🔍 **搜索过滤** - 实时过滤，支持过滤 Heartbeat 消息
- 🎨 **暗色主题** - 简洁美观的深色界面

## 使用方法

### 1. 列出最近的 Sessions

```bash
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --list
```

### 2. 查看调用链

```bash
# 通过 session ID
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <session_id>

# 通过完整路径
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session /path/to/session.jsonl
```

### 3. 选择输出格式

```bash
# 文本格式
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <id> --format text

# Markdown 格式
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <id> --format markdown

# Timeline 格式
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <id> --format timeline

# HTML 交互式界面 ⭐推荐
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <id> --format html --output trace.html
```

### 4. 在浏览器中查看

```bash
# 生成 HTML 后自动打开
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --session <id> --format html --output /tmp/trace.html
open /tmp/trace.html
```

## HTML 界面功能

| 功能 | 说明 |
|-----|------|
| **调用流程** | 展示 User → Thinking → CALL → Result → Response |
| **工具统计** | 卡片展示各工具调用次数 |
| **费用** | Token 和费用分布图表 |
| **搜索** | 实时过滤调用记录 |
| **过滤 Heartbeat** | 默认过滤心跳消息 |

### 流程颜色

- **USER** (绿色) - 用户消息
- **THINKING** (紫色) - AI 思考过程
- **CALL →** (橙色) - 工具调用
- **← RESULT** (绿色) - 工具返回结果
- **RESPONSE** (蓝色) - 最终回复

### 缩进

从用户输入到最终 Response 之间的所有步骤都会缩进，方便追踪单次请求的完整流程。

## Session 文件位置

- 默认路径: `~/.openclaw/agents/main/sessions/`
- 文件格式: `{session_id}.jsonl`

## 工作原理

1. 读取 `~/.openclaw/agents/main/sessions/*.jsonl` 文件
2. 解析 JSONL 格式的 session 事件
3. 提取:
   - 用户消息 (User)
   - LLM 响应 (Assistant) + Thinking
   - Tool 调用 (toolCall)
   - Tool 返回结果 (toolResult)
   - Token 使用量和费用
4. 按格式输出可视化结果

## 示例

```bash
# 列出最近 5 个 session
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py --list --limit 5

# 查看指定 session 的 HTML 可视化
python3 ~/.openclaw/workspace/skills/openclaw-trace/bin/trace_viewer.py \
  --session ac2381f5-5254-466f-8f0c-e9ace0724bba \
  --format html \
  --output ~/Desktop/trace.html
```

## GitHub

- Repository: https://github.com/openclaw/openclaw
- Skills Directory: `workspace/skills/openclaw-trace/`
