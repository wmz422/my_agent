# 回答展示样例

这是一段中文回答，用来检查终端中的 **加粗**、*强调* 和 `行内代码`。这一段保留为较长的连续文字，便于观察较窄终端中的自动换行，确认内容没有被裁掉或与下一条输入提示挤在一起。

## 操作步骤

1. 创建 Session 并提交问题。
2. 等待本轮处理完成。
3. 展示完整回答，再接收下一条输入。

需要保留的内容：

- 原始 Markdown 正文。
- 模型和工具的协议记录。
- 正确的代码缩进和中文文字。

> 渲染负责显示，Session 负责保存原始记录。

## Python 代码

```python
history = [{"role": "user", "content": "你好"}]
for record in history:
    print(record["content"])
```

## JSON 记录

```json
{"role": "user", "content": "中文与 [red] 方括号都属于原文"}
```

## 职责对照

| 部分 | 职责 |
| --- | --- |
| UI | 输入和展示 |
| Core | 单轮对话与工具循环 |
| Session | 历史记录与保存加载 |

参考 [Rich Markdown 文档](https://rich.readthedocs.io/en/stable/markdown.html)。
