"""
术语表生成器 — 根据角色参考图生成统一的服装/配饰术语表
用于 batch_caption.py 打标时保持描述一致性
"""

import json
import sys
import base64
import requests
from pathlib import Path

# ============ 配置区 ============
# 支持环境变量覆盖（GUI调用时使用）
import os

# LM Studio API 地址
API_URL = os.environ.get("CAPTION_API_URL", "http://localhost:1234/v1/chat/completions")

# 模型名
MODEL = os.environ.get("CAPTION_MODEL", "qwen3.5-9b-uncensored-hauhaucs-aggressive")

# 输出文件名
OUTPUT_FILE = "glossary.json"
# ================================

SYSTEM_PROMPT = """You are a visual analysis assistant for LoRA training dataset preparation.

Your task: Extract clothing and accessories from the character reference image as SIMPLE tags.

Rules:
1. ONLY extract items that can be worn/changed (clothing, accessories, shoes, etc.)
2. DO NOT include character-defining features (hair color, eye color, skin tone, body type, face shape)
3. Use SIMPLE, SHORT tags (1-3 words max) - LoRA will learn to merge details automatically
4. Do NOT include material, trim, or decorative details unless they are the MAIN feature
5. Use standard booru-style tags when possible

Output format (JSON):
{
  "items": [
    {"id": "capelet", "tag": "white capelet"},
    {"id": "necktie", "tag": "yellow necktie"},
    ...
  ]
}

Keep it simple. Example: "white capelet with red and gold trim" → "white capelet"
Example: "yellow necktie with decorative clasp" → "yellow necktie" """


def encode_image(image_path: str) -> tuple[str, str]:
    """编码图片为base64，返回 (base64, mime_type)"""
    path = Path(image_path)
    ext = path.suffix.lower()
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(ext, "image/png")
    
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return b64, mime


def generate_glossary(image_path: str) -> dict:
    """调用视觉模型生成术语表"""
    b64, mime = encode_image(image_path)
    
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Analyze this character reference image and extract all clothing/accessory items with their descriptions."},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        ],
        "temperature": 0.2,
        "max_tokens": 2048,
    }
    
    resp = requests.post(API_URL, json=payload, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    
    msg = data["choices"][0]["message"]
    content = (msg.get("content") or msg.get("reasoning_content") or "").strip()
    
    # 尝试解析JSON
    # 先找到JSON部分（可能被包裹在```json ... ```中）
    if "```json" in content:
        json_str = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        json_str = content.split("```")[1].split("```")[0].strip()
    else:
        # 尝试直接解析整个内容
        json_str = content
    
    try:
        result = json.loads(json_str)
    except json.JSONDecodeError:
        # 如果解析失败，返回原始内容
        result = {"raw_output": content, "error": "Failed to parse JSON"}
    
    return result


def main():
    if len(sys.argv) < 2:
        print("用法: python generate_glossary.py <参考图路径> [输出文件名]")
        print("示例: python generate_glossary.py reference.png glossary.json")
        sys.exit(1)
    
    image_path = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else OUTPUT_FILE
    
    if not Path(image_path).exists():
        print(f"错误：图片不存在 → {image_path}")
        sys.exit(1)
    
    print(f"正在分析参考图: {image_path}")
    print("-" * 60)
    
    try:
        glossary = generate_glossary(image_path)
        
        if "error" in glossary:
            print(f"错误：{glossary['error']}")
            print(f"原始输出:\n{glossary.get('raw_output', '')}")
            sys.exit(1)
        
        # 保存到文件
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(glossary, f, indent=2, ensure_ascii=False)
        
        print(f"✅ 术语表已生成: {output_file}")
        print("-" * 60)
        print(json.dumps(glossary, indent=2, ensure_ascii=False))
        
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
