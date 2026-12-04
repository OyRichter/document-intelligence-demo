# -*- coding: utf-8 -*-
"""可选的 DeepSeek 生成层；未配置 Key 时由调用方回退到抽取式回答。"""
import os
import requests

API_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/chat/completions")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def enabled():
    return bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())


def answer(question, contexts):
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")
    context_text = "\n\n".join(
        f'[{i + 1}] 《{c["title"]}》\n{c["text"]}' for i, c in enumerate(contexts)
    )
    system = (
        "你是一个文献智能化处理助手。只根据给定资料回答，不要编造。"
        "如果资料不足以回答，请明确说明缺少什么信息。"
        "回答要简洁，并在句末用 [1] [2] 标注引用的资料来源。"
    )
    user = f"资料：\n{context_text}\n\n问题：{question}"
    resp = requests.post(
        API_URL,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
            "max_tokens": 800,
        },
        timeout=40,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()
