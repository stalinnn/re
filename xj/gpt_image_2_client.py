from __future__ import annotations

import base64
from pathlib import Path

from openai import OpenAI


# ==================== 基础配置 ====================
API_KEY = "sk-GM3HOtG27GnnAwIv6c8e5b1b145c490187006273A04bDeC6"
BASE_URL = "https://api.apiyi.com/v1"
MODEL = "gpt-image-2"


# ==================== 统一图片处理配置 ====================
# 如果 IMAGE_PATHS 为空列表，则执行纯生图。
# 如果 IMAGE_PATHS 有 1 张或多张图，则执行图片编辑/融合。
IMAGE_PATHS = [
    Path("new/图书馆特写.jpeg"),
]

PROMPT = "把图1人物放进图2场景，沿用图3的色彩风格，保持光线一致"
SIZE = "1024x1536"
# 1024x1024	方形 1:1	1K
# 1536x1024	横版 3:2	1K
# 1024x1536	竖版 2:3	1K
# 2048x2048	方形 1:1	2K
# 2048x1152	横版 16:9	2K
# 3840x2160	横版 16:9	4K
# 2160x3840 竖版 9:16	4K
QUALITY = "high"
OUTPUT_FORMAT = "png"
OUTPUT_COMPRESSION = 85
OUTPUT_PATH = Path("result.png")


def build_client() -> OpenAI:
    if not API_KEY or API_KEY == "sk-your-api-key":
        raise ValueError("请先在文件里填入真实 API_KEY")
    return OpenAI(api_key=API_KEY, base_url=BASE_URL)


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def save_b64_image(b64_data: str, output_path: Path) -> Path:
    ensure_parent(output_path)
    output_path.write_bytes(base64.b64decode(b64_data))
    return output_path


def process_image(client: OpenAI) -> Path:
    if not IMAGE_PATHS:
        resp = client.images.generate(
            model=MODEL,
            prompt=PROMPT,
            size=SIZE,
            quality=QUALITY,
            output_format=OUTPUT_FORMAT,
            output_compression=OUTPUT_COMPRESSION,
        )
        return save_b64_image(resp.data[0].b64_json, OUTPUT_PATH)

    missing = [str(path) for path in IMAGE_PATHS if not path.exists()]
    if missing:
        raise FileNotFoundError(f"以下图片不存在: {', '.join(missing)}")

    opened_files = [path.open("rb") for path in IMAGE_PATHS]
    try:
        resp = client.images.edit(
            model=MODEL,
            image=opened_files,
            prompt=PROMPT,
            size=SIZE,
            quality=QUALITY,
        )
    finally:
        for file_obj in opened_files:
            file_obj.close()

    return save_b64_image(resp.data[0].b64_json, OUTPUT_PATH)


def main() -> None:
    client = build_client()
    output_path = process_image(client)

    if IMAGE_PATHS:
        print(f"编辑成功：{output_path}")
    else:
        print(f"生成成功：{output_path}")


if __name__ == "__main__":
    main()
