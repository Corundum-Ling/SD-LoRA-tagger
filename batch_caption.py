"""
批量图片打标脚本 - 用于 LoRA 训练集
"""

import os
import sys
import base64
import json
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# ============ 配置区 ============

# 图片文件夹路径
IMAGE_DIR = r"D:\OMP_Workspace\2-项目开发\3-LoRA自动打标\test_sample"

# LM Studio API 地址
API_URL = os.environ.get("CAPTION_API_URL", "http://localhost:1234/v1/chat/completions")

# 模型名
MODEL = os.environ.get("CAPTION_MODEL", "qwen3.5-9b-uncensored-hauhaucs-aggressive")

# 触发词
TRIGGER_WORD = os.environ.get("CAPTION_TRIGGER", "eustia")

# 标签风格
STYLE = os.environ.get("CAPTION_STYLE", "hybrid")

# 最大标签数量
MAX_TAGS = int(os.environ.get("CAPTION_MAX_TAGS", "100"))

# 标签语言
LANGUAGE = "en"

# 并发数
CONCURRENCY = int(os.environ.get("CAPTION_CONCURRENCY", "1"))

# 图片格式
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

# 跳过已有 txt 的图片
SKIP_EXISTING = True

# ================================

PROMPTS = {
    "tags": {
        "en": (
            f"Analyze this image for a character LoRA training dataset. Generate up to {MAX_TAGS} comma-separated tags.\n\n"
            "Rules:\n"
            "1. DO NOT tag character-defining features: hair color/style, eye color, skin tone, body type, face shape.\n"
            "2. Focus on: clothing, accessories, pose, expression, background, lighting, art style.\n"
            "3. Be CONCISE - avoid redundant tags. Each tag should add new information.\n"
            "4. Use SHORT tags (1-3 words each). Merge related descriptors.\n\n"
            "Output ONLY the tags, separated by commas. No explanations."
        ),
        "zh": (
            f"分析这张图片，为角色 LoRA 训练集生成最多 {MAX_TAGS} 个逗号分隔的标签。\n\n"
            "规则：\n"
            "1. 不要给角色固有外貌特征打标签：发色、发型、瞳色、肤色、体型、脸型。\n"
            "2. 重点关注：服装、配饰、姿势、表情、背景、光照、画风。\n"
            "3. 简洁为主，避免冗余标签。\n"
            "4. 使用简短标签（1-3个词）。\n\n"
            "只输出标签，用逗号分隔，不要解释。"
        ),
    },
    "describe": {
        "en": (
            "Describe this image for a character LoRA training dataset.\n\n"
            "Rules:\n"
            "1. DO NOT describe character-defining features: hair color/style, eye color, skin tone, body type, face shape.\n"
            "2. Focus on: clothing, accessories, pose, expression, background, lighting, mood.\n"
            "3. Be specific but concise. Use natural English sentences.\n\n"
            "Example (character has pink hair and purple eyes — do NOT mention these):\n"
            "Wearing a white blouse with yellow necktie and red capelet, dark corset, red skirt. "
            "Standing with hands clasped, gentle smile, looking at viewer. Black background."
        ),
        "zh": (
            "为角色 LoRA 训练集描述这张图片。\n\n"
            "规则：\n"
            "1. 不要描述角色固有外貌特征：发色、发型、瞳色、肤色、体型、脸型。\n"
            "2. 重点描述：服装、配饰、姿势、表情、背景、光照、氛围。\n"
            "3. 具体但简洁，使用自然语言。\n\n"
            "示例（角色有粉色长发和紫色眼睛——不要提及）：\n"
            "穿着白色衬衫配黄色领带和红色披肩，深色束腰，红色短裙。"
            "双手交握站立，温柔微笑，面向观众。黑色背景。"
        ),
    },
    "booru": {
        "en": (
            f"Analyze this image for a character LoRA training dataset. Generate booru-style tags (up to {MAX_TAGS}).\n\n"
            "Rules:\n"
            "1. DO NOT tag character-defining features: hair color/style, eye color, skin tone, body type, face shape.\n"
            "2. Use underscore_format for multi-word tags.\n"
            "3. Include: clothing, accessories, pose, expression, background, art style.\n"
            "4. Be CONCISE - avoid redundant tags.\n\n"
            "Output ONLY the tags, separated by commas."
        ),
        "zh": (
            f"分析这张图片，为角色 LoRA 训练集生成 booru 风格标签（最多 {MAX_TAGS} 个）。\n\n"
            "规则：\n"
            "1. 不要给角色固有外貌特征打标签：发色、发型、瞳色、肤色、体型、脸型。\n"
            "2. 多词标签用下划线连接。\n"
            "3. 包含：服装、配饰、姿势、表情、背景、画风。\n"
            "4. 简洁为主，避免冗余。\n\n"
            "只输出标签，逗号分隔。"
        ),
    },
    "hybrid": {
        "en": (
            "Analyze this image for a character LoRA training dataset. Generate a caption with these rules:\n\n"
            "1. DO NOT tag character-defining features: hair color/style, eye color, skin tone, "
            "body type, face shape, or any fixed physical trait. These are learned by the trigger word.\n\n"
            "2. Use a natural mix of short tags and phrases:\n"
            "   - Simple items (clothing, accessories): short tags like 'white blouse, yellow necktie'\n"
            "   - Complex descriptions (pose, expression, background): natural phrases like 'standing with hands clasped, gentle smile'\n"
            "   - Do NOT force a strict tag/sentence separation - blend them naturally\n\n"
            "3. Be CONCISE - avoid redundant or obvious tags. Each tag should add new information.\n\n"
            "4. Output as a single flowing description, comma-separated. No periods, no line breaks.\n\n"
            "Example (character has pink hair and purple eyes — these are NOT tagged):\n"
            "white blouse, yellow necktie, red capelet, dark corset, red skirt. Standing with hands clasped, gentle smile, looking at viewer, black background"
        ),
        "zh": (
            "分析这张图片，为角色 LoRA 训练集生成标签，规则如下：\n\n"
            "1. 不要给角色固有外貌特征打标签：发色、发型、瞳色、肤色、体型、脸型等。"
            "这些特征由触发词学习，绝对不能出现在标签中。\n\n"
            "2. 会变化的服饰、配件、道具：用简短英文 TAGS，逗号分隔。"
            "相关描述合并为一个短语（如 'red silk dress' 而不是 'red dress, silk dress'）。\n\n"
            "3. 动作、姿势、表情、背景、场景、光影氛围：用英文自然语言句子描述。\n\n"
            "4. 输出格式：先 tags（如果有），句号，再自然语言。不要换行。\n"
            "5. 如果角色大部分图片穿同一套衣服，减少对它的描述。\n\n"
            "示例输出（角色有白色长发和蓝色眼睛——这些不打标签）：\n"
            "black school uniform, red ribbon. "
            "Sitting at a classroom desk by the window, reading a book, afternoon sunlight casting soft shadows, peaceful expression."
        ),
    },
}



def find_glossary(image_path: str) -> str:
    """根据图片名自动查找匹配的术语表"""
    img_stem = Path(image_path).stem.lower()
    img_dir = Path(image_path).parent
    script_dir = Path(__file__).parent
    
    # 先从图片目录查找，再从脚本目录查找
    search_dirs = [img_dir] if img_dir != script_dir else []
    search_dirs.append(script_dir)
    
    # 收集所有匹配的候选，按精确度排序
    candidates = []
    for search_dir in search_dirs:
        for json_file in search_dir.glob("*.json"):
            if json_file.name.startswith("_"):
                continue
            json_stem = json_file.stem.lower()
            
            # 匹配规则：json名是图片名的前缀（用_分隔）
            # changfu_no5.png 匹配 changfu.json（前缀匹配）
            # changfu_no5.png 也匹配 changfu_no5.json（精确匹配）
            if img_stem == json_stem:
                # 精确匹配，直接返回
                return str(json_file)
            elif img_stem.startswith(json_stem + "_") or img_stem.startswith(json_stem + "-"):
                # 前缀匹配（changfu 匹配 changfu_no5）
                candidates.append((len(json_stem), str(json_file)))
    
    # 返回最长匹配（最精确的）
    if candidates:
        candidates.sort(key=lambda x: -x[0])  # 按长度降序
        return candidates[0][1]
    
    return ""


def load_glossary(image_path: str) -> str:
    """加载术语表，返回格式化的字符串用于prompt"""
    glossary_file = find_glossary(image_path)
    
    if not glossary_file:
        return ""
    
    path = Path(glossary_file)
    if not path.exists():
        return ""
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        items = data.get("items", [])
        if not items:
            return ""
        
        # 格式化为简单标签列表
        tags = [item.get("tag", item.get("id", "")) for item in items if item.get("tag") or item.get("id")]
        if not tags:
            return ""
        
        return f"REFERENCE OUTFIT TAGS (use when outfit matches): {', '.join(tags)}"
    except Exception as e:
        return ""
def encode_image(image_path: str) -> str:
    """将图片编码为 base64"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def get_mime_type(ext: str) -> str:
    """获取 MIME 类型"""
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
    }.get(ext, "image/png")


def caption_image(image_path: str) -> str:
    """调用 LM Studio API 为单张图片生成标签"""
    ext = Path(image_path).suffix.lower()
    b64 = encode_image(image_path)
    mime = get_mime_type(ext)
    
    # 构建prompt，如果有术语表则追加
    base_prompt = PROMPTS[STYLE][LANGUAGE]
    glossary_text = load_glossary(image_path)
    if glossary_text:
        prompt = f"{base_prompt}\n\n{glossary_text}"
    else:
        prompt = base_prompt

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"},
                    },
                ],
            }
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
    }

    resp = requests.post(API_URL, json=payload, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    msg = data["choices"][0]["message"]
    # 优先取 content
    content = (msg.get("content") or "").strip()
    
    # 如果 content 为空，从 reasoning_content 提取最终标签
    if not content:
        reasoning = (msg.get("reasoning_content") or "").strip()
        if reasoning:
            # 取最后几行作为最终输出（跳过思考过程）
            lines = reasoning.split("\n")
            # 从后往前找，跳过空行，取最后的非空行
            for i in range(len(lines) - 1, -1, -1):
                line = lines[i].strip()
                if line and not line.startswith("*") and not line.startswith("-"):
                    content = line
                    break
    
    caption = content
    # 拼接触发词
    if TRIGGER_WORD:
        caption = f"{TRIGGER_WORD}, {caption}"
    return caption


def process_image(image_path: str) -> tuple[str, str, bool]:
    """处理单张图片，返回 (路径, 标签, 是否成功)"""
    txt_path = Path(image_path).with_suffix(".txt")

    if SKIP_EXISTING and txt_path.exists():
        return image_path, "(skipped, already exists)", False

    try:
        caption = caption_image(image_path)
        # 写入 txt 文件
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(caption)
        return image_path, caption, True
    except Exception as e:
        return image_path, f"ERROR: {e}", False


def main():
    # 支持命令行参数传入目录
    image_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(IMAGE_DIR)
    if not image_dir.exists():
        print(f"错误：图片目录不存在 → {image_dir}")
        sys.exit(1)

    # 收集所有图片
    images = sorted(
        [str(f) for f in image_dir.iterdir() if f.suffix.lower() in IMAGE_EXTS]
    )

    if not images:
        print(f"错误：目录下没有图片 → {image_dir}")
        sys.exit(1)

    print(f"找到 {len(images)} 张图片")
    print(f"风格：{STYLE} | 语言：{LANGUAGE} | 并发：{CONCURRENCY}")
    print(f"跳过已有标签：{'是' if SKIP_EXISTING else '否'}")
    print("-" * 60)

    success = 0
    skipped = 0
    failed = 0

    if CONCURRENCY <= 1:
        # 串行处理
        for i, img in enumerate(images, 1):
            name = Path(img).name
            print(f"[{i}/{len(images)}] PROCESSING {name}")
            path, caption, ok = process_image(img)
            if ok:
                success += 1
                print(f"[{i}/{len(images)}] OK {name}")
                print(f"  → {caption[:100]}{'...' if len(caption) > 100 else ''}")
            elif "(skipped" in caption:
                skipped += 1
                print(f"[{i}/{len(images)}] SKIP {name} (已存在)")
            else:
                failed += 1
                print(f"[{i}/{len(images)}] FAIL {name} | {caption}")
    else:
        # 并发处理
        with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
            futures = {pool.submit(process_image, img): img for img in images}
            for i, future in enumerate(as_completed(futures), 1):
                path, caption, ok = future.result()
                name = Path(path).name
                if ok:
                    success += 1
                    print(f"[{i}/{len(images)}] OK {name}")
                    print(f"  → {caption[:100]}{'...' if len(caption) > 100 else ''}")
                elif "(skipped" in caption:
                    skipped += 1
                    print(f"[{i}/{len(images)}] SKIP {name} (已存在)")
                else:
                    failed += 1
                    print(f"[{i}/{len(images)}] FAIL {name} | {caption}")

    print("-" * 60)
    print(f"完成！成功：{success} | 跳过：{skipped} | 失败：{failed}")


if __name__ == "__main__":
    main()
