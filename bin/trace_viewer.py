#!/usr/bin/env python3
"""
OpenClaw Session Trace Visualizer
解析并可视化 OpenClaw 的 session 调用链
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import argparse

# 默认 session 目录
DEFAULT_SESSIONS_DIR = os.path.expanduser("~/.openclaw/agents/main/sessions")


class SessionTraceParser:
    """解析 session jsonl 文件"""
    
    def __init__(self, session_path: str):
        self.session_path = session_path
        self.events = []
        self.metadata = {}
        
    def parse(self) -> Dict[str, Any]:
        """解析 session 文件"""
        with open(self.session_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        event = json.loads(line)
                        self.events.append(event)
                    except json.JSONDecodeError:
                        continue
        
        # 提取元数据
        if self.events and self.events[0].get('type') == 'session':
            self.metadata = self.events[0]
            
        return self.get_trace()
    
    def get_trace(self) -> Dict[str, Any]:
        """获取完整的调用链"""
        trace = {
            'metadata': self.metadata,
            'steps': [],
            'tools': [],
            'llm_calls': [],
            'total_cost': 0.0,
            'total_tokens': 0
        }
        
        for event in self.events:
            if event.get('type') == 'message':
                msg = event.get('message', {})
                role = msg.get('role')
                content = msg.get('content', [])
                
                step = {
                    'timestamp': event.get('timestamp'),
                    'role': role,
                    'thinking': None,
                    'tool_calls': [],
                    'text': '',
                    'usage': msg.get('usage', {})
                }
                
                for item in content:
                    if item.get('type') == 'thinking':
                        step['thinking'] = item.get('thinking', '')[:200]
                    elif item.get('type') == 'text':
                        step['text'] = item.get('text', '')
                    elif item.get('type') == 'toolCall':
                        tool_call = {
                            'id': item.get('id'),
                            'name': item.get('name'),
                            'arguments': item.get('arguments', {})
                        }
                        step['tool_calls'].append(tool_call)
                        trace['tools'].append(tool_call)
                        
                # 统计 LLM 调用
                if role == 'assistant' and content:
                    trace['llm_calls'].append(step)
                    
                # 累加费用
                usage = msg.get('usage', {})
                if usage:
                    cost = usage.get('cost', {})
                    if isinstance(cost, dict):
                        trace['total_cost'] += cost.get('total', 0)
                    trace['total_tokens'] += usage.get('totalTokens', 0)
                    
                trace['steps'].append(step)
                
        return trace


class TraceVisualizer:
    """可视化调用链"""
    
    HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OpenClaw Trace Viewer</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        :root {
            --primary: #2563eb; --success: #10b981; --warning: #f59e0b;
            --danger: #ef4444; --bg: #f8fafc; --card-bg: #ffffff;
            --text: #1e293b; --text-light: #64748b; --border: #e2e8f0;
        }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
        .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 16px; margin-bottom: 24px; }
        .header h1 { font-size: 28px; margin-bottom: 8px; }
        .header .meta { display: flex; gap: 24px; flex-wrap: wrap; font-size: 14px; opacity: 0.9; }
        .header .meta-item { display: flex; align-items: center; gap: 6px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }
        .stat-card { background: var(--card-bg); padding: 20px; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .stat-card .label { font-size: 13px; color: var(--text-light); margin-bottom: 4px; }
        .stat-card .value { font-size: 24px; font-weight: 600; color: var(--primary); }
        .stat-card .value.success { color: var(--success); }
        .stat-card .value.warning { color: var(--warning); }
        .stat-card .value.danger { color: var(--danger); }
        .tabs { display: flex; gap: 8px; margin-bottom: 20px; border-bottom: 2px solid var(--border); padding-bottom: 8px; }
        .tab { padding: 8px 16px; border: none; background: none; cursor: pointer; font-size: 14px; font-weight: 500; color: var(--text-light); border-radius: 6px; transition: all 0.2s; }
        .tab:hover { background: var(--bg); }
        .tab.active { background: var(--primary); color: white; }
        .timeline { position: relative; padding-left: 30px; }
        .timeline::before { content: ''; position: absolute; left: 8px; top: 0; bottom: 0; width: 2px; background: var(--border); }
        .timeline-item { position: relative; margin-bottom: 20px; padding: 16px; background: var(--card-bg); border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); transition: all 0.2s; }
        .timeline-item:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.15); transform: translateX(4px); }
        .timeline-item::before { content: ''; position: absolute; left: -26px; top: 20px; width: 12px; height: 12px; border-radius: 50%; background: var(--primary); border: 2px solid white; box-shadow: 0 0 0 2px var(--primary); }
        .timeline-item.user::before { background: var(--success); box-shadow: 0 0 0 2px var(--success); }
        .timeline-item.assistant::before { background: var(--primary); box-shadow: 0 0 0 2px var(--primary); }
        .timeline-item.tool-call::before { background: var(--warning); box-shadow: 0 0 0 2px var(--warning); }
        .timeline-item.tool-result::before { background: var(--success); box-shadow: 0 0 0 2px var(--success); }
        .timeline-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
        .timeline-role { font-weight: 600; font-size: 13px; padding: 2px 8px; border-radius: 4px; }
        .timeline-role.user { background: #d1fae5; color: #065f46; }
        .timeline-role.assistant { background: #dbeafe; color: #1e40af; }
        .timeline-role.tool-call { background: #fef3c7; color: #92400e; }
        .timeline-role.tool-result { background: #d1fae5; color: #065f46; }
        .timeline-time { font-size: 12px; color: var(--text-light); }
        .timeline-content { font-size: 14px; color: var(--text); }
        .timeline-content.thinking { background: #f1f5f9; padding: 10px; border-radius: 6px; border-left: 3px solid var(--primary); font-size: 13px; color: var(--text-light); }
        .timeline-content.tool-args { background: #fffbeb; padding: 10px; border-radius: 6px; font-family: monospace; font-size: 12px; overflow-x: auto; white-space: pre-wrap; word-break: break-all; }
        .timeline-content.tool-result { background: #f0fdf4; padding: 10px; border-radius: 6px; font-family: monospace; font-size: 12px; max-height: 100px; overflow-y: auto; white-space: pre-wrap; word-break: break-all; }
        .tool-stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
        .tool-stat { background: var(--card-bg); padding: 16px; border-radius: 10px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .tool-stat .icon { font-size: 24px; margin-bottom: 8px; }
        .tool-stat .name { font-weight: 600; font-size: 14px; margin-bottom: 4px; }
        .tool-stat .count { font-size: 20px; font-weight: 700; color: var(--primary); }
        .chart-container { background: var(--card-bg); padding: 20px; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
        .chart-title { font-size: 16px; font-weight: 600; margin-bottom: 16px; }
        .bar-chart { display: flex; flex-direction: column; gap: 8px; }
        .bar-item { display: flex; align-items: center; gap: 12px; }
        .bar-label { width: 100px; font-size: 13px; flex-shrink: 0; }
        .bar-value { width: 80px; text-align: right; font-size: 13px; font-weight: 600; }
        .bar-track { flex: 1; height: 24px; background: var(--bg); border-radius: 4px; overflow: hidden; }
        .bar-fill { height: 100%; background: linear-gradient(90deg, var(--primary), #60a5fa); border-radius: 4px; transition: width 0.5s ease; }
        .section { display: none; }
        .section.active { display: block; }
        .search-box { margin-bottom: 20px; }
        .search-input { width: 100%; padding: 12px 16px; border: 2px solid var(--border); border-radius: 8px; font-size: 14px; transition: border-color 0.2s; }
        .search-input:focus { outline: none; border-color: var(--primary); }
        @media (max-width: 768px) { .header .meta { flex-direction: column; gap: 8px; } .stats-grid { grid-template-columns: repeat(2, 1fr); } }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔍 OpenClaw Session Trace</h1>
            <div class="meta">
                <div class="meta-item"><span>📁</span><span id="sessionId">{{SESSION_ID}}</span></div>
                <div class="meta-item"><span>📂</span><span id="cwd">{{CWD}}</span></div>
                <div class="meta-item"><span>💰</span><span id="totalCost">${{TOTAL_COST}}</span></div>
                <div class="meta-item"><span>📊</span><span id="totalTokens">{{TOTAL_TOKENS}}</span></div>
            </div>
        </div>
        <div class="stats-grid">
            <div class="stat-card"><div class="label">LLM 调用次数</div><div class="value" id="llmCount">{{LLM_COUNT}}</div></div>
            <div class="stat-card"><div class="label">Tool 调用次数</div><div class="value success" id="toolCount">{{TOOL_COUNT}}</div></div>
            <div class="stat-card"><div class="label">用户消息</div><div class="value warning" id="userCount">{{USER_COUNT}}</div></div>
            <div class="stat-card"><div class="label">总费用 (USD)</div><div class="value danger" id="costDisplay">${{TOTAL_COST}}</div></div>
        </div>
        <div class="tabs">
            <button class="tab active" data-tab="timeline">📜 时间线</button>
            <button class="tab" data-tab="tools">🔧 工具统计</button>
            <button class="tab" data-tab="costs">💰 费用分析</button>
        </div>
        <div class="search-box"><input type="text" class="search-input" placeholder="🔍 搜索调用记录..." id="searchInput"></div>
        <div class="section active" id="timelineSection"><div class="timeline" id="timeline">{{TIMELINE}}</div></div>
        <div class="section" id="toolsSection"><div class="tool-stats" id="toolStats">{{TOOL_STATS}}</div></div>
        <div class="section" id="costsSection">
            <div class="chart-container"><div class="chart-title">📊 Token 使用分布</div><div class="bar-chart" id="tokenChart">{{TOKEN_CHART}}</div></div>
            <div class="chart-container"><div class="chart-title">💵 费用分布</div><div class="bar-chart" id="costChart">{{COST_CHART}}</div></div>
        </div>
    </div>
    <script>
        const traceData = {{TRACE_JSON}};
        function init() { renderHeader(); renderStats(); renderTimeline(); renderToolStats(); renderCostCharts(); setupTabs(); setupSearch(); }
        function renderHeader() { const meta = traceData.metadata || {}; document.getElementById('sessionId').textContent = (meta.id || '').substring(0, 8); document.getElementById('cwd').textContent = (meta.cwd || '').split('/').pop(); document.getElementById('totalCost').textContent = '$' + (traceData.total_cost || 0).toFixed(4); document.getElementById('totalTokens').textContent = (traceData.total_tokens || 0).toLocaleString(); }
        function renderStats() { const steps = traceData.steps || []; const llmCalls = traceData.llm_calls || []; const tools = traceData.tools || []; const userCount = steps.filter(s => s.role === 'user').length; document.getElementById('llmCount').textContent = llmCalls.length; document.getElementById('toolCount').textContent = tools.length; document.getElementById('userCount').textContent = userCount; }
        function renderTimeline() { const timeline = document.getElementById('timeline'); const steps = traceData.steps || []; let html = ''; for (const step of steps) { const timestamp = formatTime(step.timestamp); const role = step.role; if (role === 'user') { const text = truncate(step.text || '', 100); html += '<div class="timeline-item user" data-search="' + escapeHtml(text) + '"><div class="timeline-header"><span class="timeline-role user">👤 User</span><span class="timeline-time">' + timestamp + '</span></div><div class="timeline-content">' + escapeHtml(text) + '</div></div>'; } else if (role === 'assistant') { if (step.thinking) { html += '<div class="timeline-item assistant" data-search="thinking"><div class="timeline-header"><span class="timeline-role assistant">🤔 Thinking</span><span class="timeline-time">' + timestamp + '</span></div><div class="timeline-content thinking">💭 ' + escapeHtml(truncate(step.thinking, 200)) + '</div></div>'; } for (const tc of (step.tool_calls || [])) { const args = JSON.stringify(tc.arguments || {}, null, 2); html += '<div class="timeline-item tool-call" data-search="' + tc.name + '"><div class="timeline-header"><span class="timeline-role tool-call">🔧 → ' + tc.name + '</span><span class="timeline-time">' + timestamp + '</span></div><div class="timeline-content tool-args">' + escapeHtml(truncate(args, 500)) + '</div></div>'; } if (step.text) { html += '<div class="timeline-item assistant" data-search="response"><div class="timeline-header"><span class="timeline-role assistant">💬 Assistant</span><span class="timeline-time">' + timestamp + '</span></div><div class="timeline-content">' + escapeHtml(truncate(step.text, 300)) + '</div></div>'; } } else if (role === 'toolResult') { const content = step.content?.[0]?.text || ''; html += '<div class="timeline-item tool-result" data-search="' + step.toolName + '"><div class="timeline-header"><span class="timeline-role tool-result">✅ ← ' + step.toolName + '</span><span class="timeline-time">' + timestamp + '</span></div><div class="timeline-content tool-result">' + escapeHtml(truncate(content, 300)) + '</div></div>'; } } timeline.innerHTML = html; }
        function renderToolStats() { const tools = traceData.tools || []; const toolCounts = {}; for (const tc of tools) { const name = tc.name || 'unknown'; toolCounts[name] = (toolCounts[name] || 0) + 1; } const sorted = Object.entries(toolCounts).sort((a, b) => b[1] - a[1]); const icons = {'exec': '⚡', 'read': '📖', 'write': '✏️', 'browser': '🌐', 'web_search': '🔍', 'web_fetch': '📥', 'message': '💬', 'memory': '🧠', 'cron': '⏰', 'image': '🖼️', 'tts': '🔊', 'default': '🔧'}; let html = ''; for (const [name, count] of sorted) { const icon = icons[name] || icons.default; html += '<div class="tool-stat"><div class="icon">' + icon + '</div><div class="name">' + name + '</div><div class="count">' + count + '</div></div>'; } document.getElementById('toolStats').innerHTML = html; }
        function renderCostCharts() { const steps = traceData.steps || []; const tokenData = {}; const costData = {}; for (const step of steps) { const usage = step.usage || {}; if (usage.input !== undefined) { const provider = usage.provider || 'unknown'; tokenData[provider] = (tokenData[provider] || 0) + (usage.input || 0) + (usage.output || 0); costData[provider] = (costData[provider] || 0) + (usage.cost?.total || 0); } } const maxToken = Math.max(...Object.values(tokenData), 1); const maxCost = Math.max(...Object.values(costData), 0.01); let tokenHtml = ''; for (const [provider, tokens] of Object.entries(tokenData).sort((a, b) => b[1] - a[1])) { const percent = (tokens / maxToken * 100).toFixed(1); tokenHtml += '<div class="bar-item"><div class="bar-label">' + provider + '</div><div class="bar-value">' + tokens.toLocaleString() + '</div><div class="bar-track"><div class="bar-fill" style="width:' + percent + '%"></div></div></div>'; } let costHtml = ''; for (const [provider, cost] of Object.entries(costData).sort((a, b) => b[1] - a[1])) { const percent = (cost / maxCost * 100).toFixed(1); costHtml += '<div class="bar-item"><div class="bar-label">' + provider + '</div><div class="bar-value">$' + cost.toFixed(4) + '</div><div class="bar-track"><div class="bar-fill" style="width:' + percent + '%"></div></div></div>'; } document.getElementById('tokenChart').innerHTML = tokenHtml; document.getElementById('costChart').innerHTML = costHtml; }
        function setupTabs() { const tabs = document.querySelectorAll('.tab'); tabs.forEach(tab => { tab.addEventListener('click', () => { tabs.forEach(t => t.classList.remove('active')); tab.classList.add('active'); document.querySelectorAll('.section').forEach(s => s.classList.remove('active')); document.getElementById(tab.dataset.tab + 'Section').classList.add('active'); }); }); }
        function setupSearch() { const input = document.getElementById('searchInput'); input.addEventListener('input', (e) => { const query = e.target.value.toLowerCase(); document.querySelectorAll('.timeline-item').forEach(item => { const searchText = item.dataset.search?.toLowerCase() || ''; item.style.display = searchText.includes(query) || query === '' ? 'block' : 'none'; }); }); }
        function formatTime(timestamp) { if (!timestamp) return ''; try { const dt = new Date(timestamp.replace('Z', '+00:00')); return dt.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' }); } catch { return timestamp.substring(11, 19); } }
        function truncate(str, len) { if (!str) return ''; return str.length > len ? str.substring(0, len) + '...' : str; }
        function escapeHtml(text) { const div = document.createElement('div'); div.textContent = text; return div.innerHTML; }
        init();
    </script>
</body>
</html>'''
    
    @staticmethod
    def format_text(trace: Dict[str, Any], max_width: int = 80) -> str:
        """生成文本格式的可视化"""
        lines = []
        metadata = trace.get('metadata', {})
        
        # 头部
        lines.append("=" * max_width)
        lines.append("🔍 OpenClaw Session Trace")
        lines.append("=" * max_width)
        
        # Session 信息
        session_id = metadata.get('id', 'Unknown')[:8]
        cwd = metadata.get('cwd', 'Unknown')
        lines.append(f"Session ID: ...{session_id}")
        lines.append(f"Working Dir: {cwd}")
        lines.append(f"Total Cost: ${trace.get('total_cost', 0):.4f}")
        lines.append(f"Total Tokens: {trace.get('total_tokens', 0):,}")
        lines.append("-" * max_width)
        
        # 调用链
        steps = trace.get('steps', [])
        tool_results = {}  # 存储 tool result
        
        for i, step in enumerate(steps, 1):
            role = step.get('role', 'unknown')
            timestamp = step.get('timestamp', '')
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    timestamp = dt.strftime('%H:%M:%S')
                except:
                    pass
            
            # 用户消息
            if role == 'user':
                text = step.get('text', '')[:100]
                lines.append(f"\n👤 [{timestamp}] User:")
                lines.append(f"   {text}{'...' if len(step.get('text', '')) > 100 else ''}")
                
            # Assistant 消息
            elif role == 'assistant':
                # Thinking
                if step.get('thinking'):
                    thinking = step['thinking'][:150]
                    lines.append(f"\n🤔 [{timestamp}] Assistant Thinking:")
                    lines.append(f"   💭 {thinking}...")
                
                # Tool Calls
                if step.get('tool_calls'):
                    for tc in step['tool_calls']:
                        args_str = json.dumps(tc.get('arguments', {}), ensure_ascii=False)[:80]
                        lines.append(f"\n🔧 [{timestamp}] → Tool: {tc['name']}")
                        lines.append(f"   Args: {args_str}...")
                
                # Text Response
                if step.get('text'):
                    text = step['text'][:200]
                    lines.append(f"\n💬 [{timestamp}] Assistant:")
                    lines.append(f"   {text}{'...' if len(step.get('text', '')) > 200 else ''}")
                    
            # Tool Result
            elif role == 'toolResult':
                tool_name = step.get('toolName', 'unknown')
                content = step.get('content', [])
                if content:
                    text = content[0].get('text', '')[:150] if isinstance(content, list) else str(content)[:150]
                    tool_results[tool_name] = text
                    lines.append(f"\n✅ [{timestamp}] ← {tool_name} Result:")
                    lines.append(f"   {text}...")
        
        lines.append("\n" + "=" * max_width)
        lines.append(f"📊 Summary: {len(trace.get('llm_calls', []))} LLM calls, {len(trace.get('tools', []))} tool calls")
        lines.append("=" * max_width)
        
        return '\n'.join(lines)
    
    @staticmethod
    def format_markdown(trace: Dict[str, Any]) -> str:
        """生成 Markdown 格式"""
        lines = []
        metadata = trace.get('metadata', {})
        
        # 头部
        lines.append("# 🔍 OpenClaw Session Trace")
        lines.append("")
        
        # Session 信息
        lines.append("## Session Info")
        lines.append(f"- **Session ID**: `{metadata.get('id', 'Unknown')}`")
        lines.append(f"- **Working Dir**: `{metadata.get('cwd', 'Unknown')}`")
        lines.append(f"- **Total Cost**: `${trace.get('total_cost', 0):.4f}`")
        lines.append(f"- **Total Tokens**: `{trace.get('total_tokens', 0):,}`")
        lines.append("")
        
        # 调用链
        lines.append("## Execution Trace")
        lines.append("")
        
        steps = trace.get('steps', [])
        for i, step in enumerate(steps, 1):
            role = step.get('role', 'unknown')
            timestamp = step.get('timestamp', '')
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    timestamp = dt.strftime('%H:%M:%S')
                except:
                    pass
            
            # 用户消息
            if role == 'user':
                text = step.get('text', '')[:100]
                lines.append(f"### 👤 [{timestamp}] User")
                lines.append(f"```\n{text}...\n```")
                lines.append("")
                
            # Assistant 消息
            elif role == 'assistant':
                # Thinking
                if step.get('thinking'):
                    thinking = step['thinking'][:200]
                    lines.append(f"### 🤔 [{timestamp}] Assistant Thinking")
                    lines.append(f"💭 {thinking}...")
                    lines.append("")
                
                # Tool Calls
                if step.get('tool_calls'):
                    for tc in step['tool_calls']:
                        args = tc.get('arguments', {})
                        args_str = json.dumps(args, ensure_ascii=False, indent=2)[:500]
                        lines.append(f"### 🔧 [{timestamp}] → Tool: `{tc['name']}`")
                        lines.append(f"```json\n{args_str}\n```")
                        lines.append("")
                
                # Text Response
                if step.get('text'):
                    text = step['text'][:300]
                    lines.append(f"### 💬 [{timestamp}] Assistant Response")
                    lines.append(f"```\n{text}...\n```")
                    lines.append("")
                    
            # Tool Result
            elif role == 'toolResult':
                tool_name = step.get('toolName', 'unknown')
                content = step.get('content', [])
                if content:
                    text = content[0].get('text', '')[:300] if isinstance(content, list) else str(content)[:300]
                    lines.append(f"### ✅ [{timestamp}] ← {tool_name} Result")
                    lines.append(f"```\n{text}...\n```")
                    lines.append("")
        
        # 统计
        lines.append("## 📊 Summary")
        lines.append(f"- LLM Calls: **{len(trace.get('llm_calls', []))}**")
        lines.append(f"- Tool Calls: **{len(trace.get('tools', []))}**")
        
        # 工具使用统计
        tool_counts = {}
        for tc in trace.get('tools', []):
            name = tc.get('name', 'unknown')
            tool_counts[name] = tool_counts.get(name, 0) + 1
            
        if tool_counts:
            lines.append("")
            lines.append("### Tool Usage")
            for name, count in sorted(tool_counts.items(), key=lambda x: -x[1]):
                lines.append(f"- `{name}`: {count}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def format_timeline(trace: Dict[str, Any]) -> str:
        """生成 Timeline 格式"""
        lines = []
        
        steps = trace.get('steps', [])
        for step in steps:
            role = step.get('role', 'unknown')
            timestamp = step.get('timestamp', '')
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    timestamp = dt.strftime('%H:%M:%S')
                except:
                    pass
            
            if role == 'user':
                text = step.get('text', '')[:50]
                lines.append(f"[{timestamp}] 👤 {text}...")
            elif role == 'assistant':
                if step.get('tool_calls'):
                    for tc in step['tool_calls']:
                        lines.append(f"[{timestamp}] 🔧 → {tc['name']}")
                if step.get('text'):
                    text = step['text'][:50]
                    lines.append(f"[{timestamp}] 💬 {text}...")
            elif role == 'toolResult':
                tool_name = step.get('toolName', 'unknown')
                lines.append(f"[{timestamp}] ✅ ← {tool_name}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def format_html(trace: Dict[str, Any]) -> str:
        """生成简化暗色主题 HTML"""
        import copy
        
        # 清理数据
        clean_trace = copy.deepcopy(trace)
        for step in clean_trace.get('steps', []):
            if step.get('text') and len(step['text']) > 400:
                step['text'] = step['text'][:400]
            if step.get('thinking') and len(step.get('thinking', '')) > 250:
                step['thinking'] = step['thinking'][:250]
            for tc in step.get('tool_calls', []):
                if tc.get('arguments'):
                    s = json.dumps(tc['arguments'], ensure_ascii=False)
                    if len(s) > 400:
                        tc['arguments'] = {'_': s[:400]}
        
        m = trace.get('metadata', {})
        st = trace.get('steps', [])
        tl = trace.get('tools', [])
        ll = trace.get('llm_calls', [])
        
        sid = (m.get('id', '')[:8]) if m.get('id') else 'N/A'
        cwd = m.get('cwd', 'N/A').split('/')[-1]
        tcost = trace.get('total_cost', 0)
        ttok = trace.get('total_tokens', 0)
        uc = len([s for s in st if s.get('role') == 'user'])
        lc = len(ll)
        toolc = len(tl)
        
        # 生成清晰流程: 用户 -> LLM响应(含thinking) -> 工具调用 -> 工具结果
        flow = ''
        in_user_block = False  # 标记是否在用户消息块中
        is_hb = False  # 标记当前用户块是否是 heartbeat
        for s in st:
            ts = TraceVisualizer._format_timestamp(s.get('timestamp', ''))
            role = s.get('role', '')
            
            if role == 'user':
                in_user_block = True
                txt = s.get('text', '')[:80]
                # 检测是否是 HEARTBEAT 消息
                full_text = s.get('text', '')
                is_hb = 'Conversation info' in full_text or 'HEARTBEAT_OK' in full_text
                hb_class = ' hb' if is_hb else ''
                flow += f'''<div class="item u{hb_class}" data-hb="{is_hb}"><div class="hd"><span class="role">USER</span><span class="tm">{ts}</span></div><div class="bd">{TraceVisualizer._esc(txt)}</div></div>'''
            
            elif role == 'assistant':
                # 在用户消息块中，所有内容都缩进
                indent = 'in' if in_user_block else ''
                hb_class = ' hb' if is_hb else ''
                
                # 先显示 thinking
                if s.get('thinking'):
                    th = TraceVisualizer._esc(s['thinking'][:200])
                    flow += f'''<div class="item a {indent}{hb_class}" data-hb="{is_hb}"><div class="hd"><span class="role">THINKING</span><span class="tm">{ts}</span></div><div class="bd th">{th}</div></div>'''
                
                # 工具调用 - 突出显示
                for tc in s.get('tool_calls', []):
                    args = json.dumps(tc.get('arguments', {}), ensure_ascii=False)[:350]
                    flow += f'''<div class="item tc {indent}{hb_class}" data-hb="{is_hb}"><div class="hd"><span class="role">CALL → {tc.get('name','')}</span><span class="tm">{ts}</span></div><div class="bd arg">{TraceVisualizer._esc(args)}</div></div>'''
                
                # 最终回复
                if s.get('text'):
                    txt = TraceVisualizer._esc(s['text'][:250])
                    flow += f'''<div class="item a {indent}{hb_class}" data-hb="{is_hb}"><div class="hd"><span class="role">RESPONSE</span><span class="tm">{ts}</span></div><div class="bd">{txt}</div></div>'''
            
            elif role == 'toolResult':
                # 工具结果也缩进
                indent = 'in' if in_user_block else ''
                hb_class = ' hb' if is_hb else ''
                cnt = s.get('content', [])
                txt = TraceVisualizer._esc(cnt[0].get('text', '')[:250] if cnt and isinstance(cnt, list) else str(cnt)[:250])
                flow += f'''<div class="item tr {indent}{hb_class}" data-hb="{is_hb}"><div class="hd"><span class="role">← {s.get('toolName','')}</span><span class="tm">{ts}</span></div><div class="bd res">{txt}</div></div>'''
        tcount = {}
        for tc in tl:
            n = tc.get('name', 'unk')
            tcount[n] = tcount.get(n, 0) + 1
        tstats = ''.join([f'''<div class="tcn"><div class="n">{n}</div><div class="c">{c}</div></div>''' for n,c in sorted(tcount.items(), key=lambda x:-x[1])])
        
        # 费用图表
        tdata, cdata = {}, {}
        for s in st:
            u = s.get('usage', {})
            if u.get('input') is not None:
                p = u.get('provider', 'unk')
                tdata[p] = tdata.get(p,0) + u.get('input',0) + u.get('output',0)
                cdata[p] = cdata.get(p,0) + u.get('cost',{}).get('total',0)
        
        mt, mc = max(list(tdata.values())+[1]), max(list(cdata.values())+[0.01])
        tchart = ''.join([f'''<div class="br"><span class="lb">{p}</span><span class="v">{t:,}</span><div class="tk"><div class="bar" style="width:{t/mt*100:.0f}%"></div></div></div>''' for p,t in sorted(tdata.items(), key=lambda x:-x[1])])
        cchart = ''.join([f'''<div class="br"><span class="lb">{p}</span><span class="v">${c:.4f}</span><div class="tk"><div class="bar" style="width:{c/mc*100:.0f}%"></div></div></div>''' for p,c in sorted(cdata.items(), key=lambda x:-x[1])])
        
        # 简化模板
        html = '''<!DOCTYPE html><html lang="zh"><head><meta charset="UTF-8"><title>OpenClaw Trace</title><style>
*{margin:0;padding:0;box-sizing:border-box}
:root{--bg:#1a1a2e;--c:#16213e;--bd:#0f3460;--t:#eaeaea;--d:#8892a0;--u:#4ecca3;--ai:#00d9ff;--th:#a855f7;--cl:#f59e0b;--re:#10b981}
body{font-family:monospace;background:var(--bg);color:var(--t);padding:20px}
.c{max-width:1000px;margin:0 auto}
.h{background:var(--c);border:1px solid var(--bd);padding:16px;border-radius:6px;margin-bottom:16px}
.h h1{font-size:18px;color:var(--ai);margin-bottom:4px}
.h .m{font-size:12px;color:var(--d)}
.s{display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.st{background:var(--c);border:1px solid var(--bd);padding:10px 16px;border-radius:4px}
.st .l{font-size:10px;color:var(--d);text-transform:uppercase}
.st .v{font-size:16px;font-weight:bold}
.st.llm .v{color:var(--ai)}.st.tool .v{color:var(--cl)}.st.msg .v{color:var(--u)}.st.cost .v{color:var(--re)}
.tb{display:flex;gap:6px;margin-bottom:12px}
.tb button{padding:6px 12px;background:var(--c);border:1px solid var(--bd);color:var(--d);cursor:pointer;border-radius:4px;font-size:12px}
.tb button:hover{border-color:var(--d)}.tb button.active{background:var(--bd);color:var(--t)}
.sec{display:none}.sec.active{display:block}
.fl{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.sr{flex:1}.sr input{width:100%;padding:8px;background:var(--c);border:1px solid var(--bd);color:var(--t);border-radius:4px}
.cb{white-space:nowrap;font-size:12px;color:var(--d)}.cb input{margin-right:4px}
.flow{display:flex;flex-direction:column;gap:4px}
.item{background:var(--c);border:1px solid var(--bd);border-radius:4px}
.item:hover{border-color:var(--ai)}
.u{border-left:3px solid var(--u)}.u .hd{background:rgba(78,204,163,0.1)}.u .role{color:var(--u)}
.u.hb{opacity:0.4}
.a{border-left:3px solid var(--ai)}.a .hd{background:rgba(0,217,255,0.1)}.a .role{color:var(--ai)}
.tc{border-left:3px solid var(--cl)}.tc.in{margin-left:20px}
.tr{border-left:3px solid var(--re)}.tr.in{margin-left:20px}
.a.in{margin-left:20px}
.hd{display:flex;justify-content:space-between;padding:6px 10px;border-bottom:1px solid var(--bd)}
.role{font-size:11px;font-weight:bold}
.tm{font-size:10px;color:var(--d)}
.bd{padding:8px 10px;font-size:12px}
.th{background:rgba(168,85,247,0.08);color:var(--th)}
.arg{background:rgba(245,158,11,0.08);white-space:pre-wrap;max-height:60px;overflow:auto;font-size:10px}
.res{background:rgba(16,185,129,0.08);white-space:pre-wrap;max-height:60px;overflow:auto;font-size:10px}
.tg{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:8px}
.tcn{background:var(--c);border:1px solid var(--bd);padding:10px;border-radius:4px;text-align:center}
.tcn .n{font-size:10px;color:var(--d)}.tcn .c{font-size:18px;color:var(--cl)}
.ch{background:var(--c);border:1px solid var(--bd);padding:12px;border-radius:4px;margin-bottom:12px}
.ch .tt{font-size:12px;color:var(--d);margin-bottom:8px}
.br{display:flex;align-items:center;gap:8px;margin-bottom:6px}
.br .lb{width:70px;font-size:11px;color:var(--d)}.br .v{width:60px;font-size:11px;text-align:right}
.br .tk{flex:1;height:12px;background:var(--bg);border-radius:2px}.br .bar{height:100%;background:var(--ai);border-radius:2px}
</style></head>
<body><div class="c">
<div class="h"><h1>OpenClaw Session Trace</h1><div class="m">ID: {{SID}} | {{CWD}} | ${{COST}} | {{TOKENS}} tokens</div></div>
<div class="s">
<div class="st llm"><div class="l">LLM</div><div class="v">{{LLM}}</div></div>
<div class="st tool"><div class="l">Tools</div><div class="v">{{TOOLS}}</div></div>
<div class="st msg"><div class="l">Msgs</div><div class="v">{{MSGS}}</div></div>
<div class="st cost"><div class="l">Cost</div><div class="v">${{COST}}</div></div>
</div>
<div class="tb"><button class="active" data-t="flow">调用流程</button><button data-t="tools">工具</button><button data-t="costs">费用</button></div>
<div class="fl"><div class="sr"><input type="text" placeholder="搜索..." id="sr"></div><label class="cb"><input type="checkbox" id="hb" checked> 过滤 Heartbeat</label></div>
<div class="sec active" id="flow">{{FLOW}}</div>
<div class="sec" id="tools"><div class="tg">{{TOOL_STATS}}</div></div>
<div class="sec" id="costs"><div class="ch"><div class="tt">Token</div>{{TOKEN_CHART}}</div><div class="ch"><div class="tt">Cost</div>{{COST_CHART}}</div></div>
</div><script>
document.querySelectorAll(".tb button").forEach(b=>{b.onclick=()=>{document.querySelectorAll(".tb button").forEach(x=>x.classList.remove("active"));document.querySelectorAll(".sec").forEach(x=>x.classList.remove("active"));b.classList.add("active");document.getElementById(b.dataset.t).classList.add("active")}});
function filterItems(){const q=document.getElementById("sr").value.toLowerCase();const hf=document.getElementById("hb").checked;document.querySelectorAll(".item").forEach(i=>{const isHb=i.dataset.hb==="True";const matchSearch=q===""||i.textContent.toLowerCase().includes(q);i.style.display=matchSearch&&(!hf||!isHb)?"block":"none"})}
document.getElementById("sr").oninput=filterItems;
document.getElementById("hb").onchange=filterItems;
filterItems();
</script></body></html>'''
        
        html = html.replace('{{SID}}', sid).replace('{{CWD}}', cwd).replace('{{COST}}', f'{tcost:.4f}').replace('{{TOKENS}}', f'{ttok:,}')
        html = html.replace('{{LLM}}', str(lc)).replace('{{TOOLS}}', str(toolc)).replace('{{MSGS}}', str(uc))
        html = html.replace('{{FLOW}}', flow).replace('{{TOOL_STATS}}', tstats).replace('{{TOKEN_CHART}}', tchart).replace('{{COST_CHART}}', cchart)
        
        html = html.replace('{{DATA}}', json.dumps(clean_trace, ensure_ascii=False, default=str))
        
        return html
    
    @staticmethod
    def _format_timestamp(ts: str) -> str:
        if not ts:
            return ''
        try:
            dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
            return dt.strftime('%H:%M:%S')
        except:
            return ts[11:19] if len(ts) > 11 else ts
    
    @staticmethod
    def _escape_html(text: str) -> str:
        if not text:
            return ''
        return (text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&#39;'))
    
    @staticmethod
    def _esc(text: str) -> str:
        """简单 HTML 转义"""
        if not text:
            return ''
        return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def list_sessions(sessions_dir: str = DEFAULT_SESSIONS_DIR, limit: int = 10) -> List[Dict]:
    """列出最近的 sessions"""
    sessions = []
    
    for f in Path(sessions_dir).glob("*.jsonl"):
        if '.jsonl.lock' in f.name:
            continue
        stat = f.stat()
        sessions.append({
            'path': str(f),
            'name': f.name,
            'size': stat.st_size,
            'modified': datetime.fromtimestamp(stat.st_mtime)
        })
    
    # 按修改时间排序
    sessions.sort(key=lambda x: x['modified'], reverse=True)
    
    return sessions[:limit]


def main():
    parser = argparse.ArgumentParser(description='OpenClaw Session Trace Visualizer')
    parser.add_argument('--list', '-l', action='store_true', help='List recent sessions')
    parser.add_argument('--session', '-s', help='Session file path or ID')
    parser.add_argument('--format', '-f', choices=['text', 'markdown', 'timeline', 'html'], default='text', help='Output format')
    parser.add_argument('--output', '-o', help='Output file')
    parser.add_argument('--limit', type=int, default=10, help='Limit sessions to show')
    
    args = parser.parse_args()
    
    # 列出 sessions
    if args.list:
        sessions = list_sessions(limit=args.limit)
        print(f"{'Session ID':<40} {'Size':>10} {'Modified':<20}")
        print("-" * 70)
        for s in sessions:
            sid = s['name'].replace('.jsonl', '')
            size_kb = s['size'] / 1024
            print(f"{sid:<40} {size_kb:>9.1f} KB {s['modified'].strftime('%Y-%m-%d %H:%M'):<20}")
        return
    
    # 解析 session
    if args.session:
        # 如果只给 ID，构造完整路径
        session_path = args.session
        if not os.path.exists(session_path):
            session_path = os.path.join(DEFAULT_SESSIONS_DIR, f"{args.session}.jsonl")
        
        if not os.path.exists(session_path):
            print(f"Session not found: {args.session}")
            return
            
        parser_obj = SessionTraceParser(session_path)
        trace = parser_obj.parse()
        
        # 根据格式输出
        if args.format == 'text':
            output = TraceVisualizer.format_text(trace)
        elif args.format == 'markdown':
            output = TraceVisualizer.format_markdown(trace)
        elif args.format == 'timeline':
            output = TraceVisualizer.format_timeline(trace)
        elif args.format == 'html':
            output = TraceVisualizer.format_html(trace)
        
        # 输出
        if args.output:
            with open(args.output, 'w') as f:
                f.write(output)
            print(f"Output written to: {args.output}")
        else:
            print(output)
    else:
        parser.print_help()
        print("\nUse --list to see recent sessions")


if __name__ == '__main__':
    main()
