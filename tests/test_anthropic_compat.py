"""
Compatibility Probe: 4 维度测试 openclaudecode.cn 中转服务兼容性。

Test 1: 基础 messages 调用（认证 + 模型可达）
Test 2: Tool use 调用（function calling 协议）
Test 3: Streaming 调用（流式协议）
Test 4: Vision 调用（多模态图像输入）

硬 gate: 全部通过才能继续 wrapper 开发。
"""
import base64
import io
import os

import pytest
from anthropic import Anthropic
from PIL import Image


def get_client() -> Anthropic:
    """
    创建 anthropic client，处理 auth_token vs api_key 的中转兼容性。

    openclaudecode.cn 用 ANTHROPIC_AUTH_TOKEN 字段，但 anthropic SDK 默认读
    api_key 参数。中转将两者视为同义，所以这里直接传 api_key= 即可。
    """
    token = os.getenv("ANTHROPIC_AUTH_TOKEN")
    base_url = os.getenv("ANTHROPIC_BASE_URL")
    assert token, "ANTHROPIC_AUTH_TOKEN not loaded from .env.local"
    assert base_url, "ANTHROPIC_BASE_URL not loaded from .env.local"
    return Anthropic(api_key=token, base_url=base_url)


def test_basic_messages():
    """
    Test 1: 基础 messages 调用，验证认证和模型可达。

    失败场景：
    - 401/403: ANTHROPIC_AUTH_TOKEN 错误或过期 → 检查 .env.local
    - ConnectionError: ANTHROPIC_BASE_URL 不可达 → 检查网络和 URL
    - 404: 模型名不被中转支持 → 检查 claude-sonnet-4-6 是否可用
    """
    client = get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=20,
        messages=[{"role": "user", "content": "say hello in one word"}],
    )
    assert response.content, "response.content is empty — model returned no content"
    assert response.content[0].text, "response.content[0].text is empty"
    assert len(response.content[0].text) > 0
    print(f"Test 1 OK: {response.content[0].text!r}")


def test_tool_use():
    """
    Test 2: Tool use 调用，验证中转支持 function calling。

    CellVoyager 的 ClaudeJupyterExecutor 依赖 tool use 协议执行 notebook cell。
    如果此测试失败，CellVoyager claude 模式无法工作。

    失败场景：
    - response 没有 tool_use block → 中转可能剥离了 tool_use 协议
    - tool_use.name 不匹配 → 中转可能修改了 tool 调用结构
    - input.city 不含 "Tokyo" → 模型理解有误（不太可能，但断言确认）
    """
    client = get_client()
    tools = [{
        "name": "get_weather",
        "description": "Get the current weather in a given city",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name"}
            },
            "required": ["city"],
        },
    }]
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=200,
        tools=tools,
        tool_choice={"type": "tool", "name": "get_weather"},
        messages=[{"role": "user", "content": "What's the weather in Tokyo?"}],
    )
    # 验证 response 包含 tool_use block
    tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
    assert len(tool_use_blocks) >= 1, (
        f"No tool_use block in response. Content types: "
        f"{[b.type for b in response.content]}. "
        f"中转可能不支持 tool use 协议。Full response: {response.content}"
    )
    tu = tool_use_blocks[0]
    assert tu.name == "get_weather", (
        f"tool_use.name = {tu.name!r}, expected 'get_weather'. "
        f"中转可能修改了 tool 调用结构。"
    )
    assert "city" in tu.input, (
        f"'city' not in tool_use.input: {tu.input!r}. "
        f"Tool input schema may not be passed through correctly."
    )
    assert "tokyo" in tu.input["city"].lower(), (
        f"Expected 'Tokyo' in city, got: {tu.input['city']!r}"
    )
    print(f"Test 2 OK: tool_use = {tu.name}({tu.input!r})")


def test_streaming():
    """
    Test 3: Streaming 调用，验证流式协议。

    CellVoyager 的实时进度反馈依赖 streaming。
    如果此测试失败，CellVoyager 仍可工作（降级为非流式），但用户体验下降。

    失败场景：
    - chunks 数量 < 3 → 中转可能将流式响应缓冲为单次返回
    - ConnectionError → 中转不支持 SSE (Server-Sent Events)
    - 空 full_text → 流式拼接逻辑有问题
    """
    client = get_client()
    chunks = []
    with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=100,
        messages=[{"role": "user", "content": "Count from 1 to 10, one number per line"}],
    ) as stream:
        for text in stream.text_stream:
            chunks.append(text)
    assert len(chunks) >= 3, (
        f"Expected at least 3 streaming chunks, got {len(chunks)}. "
        f"中转可能缓冲了流式响应。Chunks: {chunks}"
    )
    full_text = "".join(chunks)
    assert len(full_text) > 0, "Streaming produced empty text after joining all chunks"
    print(f"Test 3 OK: received {len(chunks)} chunks, full text: {full_text!r}")


def test_vision():
    """
    Test 4: Vision 调用，Phase E VLM 的前置依赖。

    Phase E 需要 LLM 解读空间热图（sq.pl.spatial_scatter 输出的 PNG）。
    如果此测试失败，Phase E 整个 VLM pipeline 需要重新设计。

    失败场景：
    - 400 BadRequest: 中转不支持 image content block → Phase E 需备选方案
    - answer 不含 "red": 模型 vision 能力异常 → 检查是否用了正确的多模态模型
    - 超时: base64 图像可能被中转拒绝（大小限制）→ 检查中转文档
    """
    client = get_client()
    # 生成 50x50 纯红色 PNG
    img = Image.new("RGB", (50, 50), (255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=20,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": img_b64,
                    },
                },
                {
                    "type": "text",
                    "text": "What color is this image? Answer in one word.",
                },
            ],
        }],
    )
    assert response.content, (
        "response.content is empty — model returned no content for vision input. "
        "中转可能剥离了 image content block。"
    )
    answer = response.content[0].text.lower().strip()
    assert "red" in answer, (
        f"Expected 'red' in answer, got: {answer!r}. "
        f"Vision capability may be impaired or the image was not processed."
    )
    print(f"Test 4 OK: vision answer = {answer!r}")
