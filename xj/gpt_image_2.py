"""
gpt-image-2-pro 使用示例
====================

通过 OpenAI 兼容接口调用 gpt-image-2 模型。

两种调用方式任选：
  - OpenAI 官方 Python SDK（推荐，已有 OpenAI 代码零迁移）
  - 纯 requests（不想装 openai 库时用）

使用前把下面两项改成你自己的：
  BASE_URL   接口地址
  API_KEY    接口 Key

接口约定（最新）
----------------
- 路径：POST /v1/images/generations
- 同步等待：服务端把任务跑完再返回标准 OpenAI 格式 {"data":[{"url": ...}]}，
  客户端不需要再轮询任何 task 接口。
- size：直接传 WIDTHxHEIGHT，如 1024x1024 / 1536x1024 / 2048x2048 / 3840x2160，任意组合。
- quality：low / medium / high，默认 low（价格依次递增）。
- response_format：url（默认）或 b64_json。
- image：可选 URL 数组，最多 6 张，作为参考图辅助生成。
- 耗时参考：low≈30s，medium≈1min，high≈2min。建议 HTTP 超时设 300 秒。
"""

import base64
import struct
import time
from pathlib import Path
import mimetypes

import requests

# ============== 必填 ==============
BASE_URL = "https://537-ai.net"
API_KEY = "sk-b3FxaRYVxaLXxjqXwLfQKZOote89zxX3Q2Vmvky7RpmVo1Mk"#defalt
#API_KEY = "sk-xowLqW6xny0omM8CzffLxnl3fkG0GAtPr0myOhX3hpVMdOH8"#gpt
MODEL = "gpt-image-2-pro"
# = "gpt-image-2"

# ============== 输出目录 ==============
OUTPUT_DIR = Path("./")
OUTPUT_DIR.mkdir(exist_ok=True)

# 同步等待，最长 900 秒（15 分钟）。
HTTP_TIMEOUT = None


# ============== 通用工具 ==============
def save_image_from_response(resp_json: dict, filename: str, output_dir: Path | None = None) -> Path:
    """从 OpenAI 风格响应里取出图片保存本地，兼容 url / b64_json。"""
    data = (resp_json.get("data") or [{}])[0]
    url = data.get("url") or ""
    b64 = data.get("b64_json") or ""

    if url:
        img_bytes = requests.get(url, timeout=120).content
    elif b64:
        if b64.startswith("data:"):
            b64 = b64.split(",", 1)[1]
        img_bytes = base64.b64decode(b64)
    else:
        raise RuntimeError(f"响应里既没有 url 也没有 b64_json: {resp_json}")

    ext = "png"
    if img_bytes[:2] == b"\xff\xd8":
        ext = "jpg"
    elif img_bytes[:4] == b"RIFF" and img_bytes[8:12] == b"WEBP":
        ext = "webp"

    target_dir = output_dir or OUTPUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{filename}.{ext}"
    out_path.write_bytes(img_bytes)

    if img_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", img_bytes[16:24])
        print(f"  已保存 {out_path}  尺寸={w}x{h}  大小={len(img_bytes):,} 字节")
    else:
        print(f"  已保存 {out_path}  大小={len(img_bytes):,} 字节")
    return out_path


def local_image_to_data_uri(file_path: str) -> str:
    """读取本地图片并转换为 Base64 Data URI 格式"""
    with open(file_path, "rb") as f:
        img_data = f.read()
    
    b64_str = base64.b64encode(img_data).decode("utf-8")
    
    # 猜测图片的 MIME 类型，默认使用 image/jpeg
    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        mime_type = "image/jpeg"
        
    return f"data:{mime_type};base64,{b64_str}"


def _post_generations(body: dict) -> dict:
    """POST /v1/images/generations，返回 JSON。同步等待直到拿到图片。"""
    t0 = time.perf_counter()
    r = requests.post(
        f"{BASE_URL}/v1/images/generations",
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        json=body,
        timeout=HTTP_TIMEOUT,
    )
    dt = time.perf_counter() - t0
    print(f"  HTTP {r.status_code}  耗时 {dt:.1f}s")
    if r.status_code != 200:
        print(f"  错误: {r.text[:400]}")
        raise RuntimeError(f"gpt-image-2 调用失败: HTTP {r.status_code}")
    return r.json()


# ============== 示例 4.5：本地参考图 ==============
def example_with_local_images():
    """读取本地图片作为参考图辅助生成，连续生成 3 张登山图。"""
    print("\n" + "=" * 60)
    print(" 示例 4.5: 带本地参考图生成 (将本地图片转为 Base64)")
    print("=" * 60)

    local_img_paths = [
        "图书馆特写.jpeg",
        # "d9a97fd4-571d-4578-aab1-fc0d1bb62aca.png",
        # "微信图片_20260424091445_384_2.jpg",
    ]
    hiking_output_dir = OUTPUT_DIR / "特写"

    try:
        img_data_uris = [local_image_to_data_uri(path) for path in local_img_paths]
    except FileNotFoundError as e:
        print(f"  找不到本地图片: {e}")
        return

    variants = [
        # "刚到帐篷坐下入住",
        # "蹲下生火做饭",
        # "深夜安眠",
        # "正面",
        # "侧面",
        # "随意",
        "",
    ]
    batch_ts = time.strftime("%Y%m%d_%H%M%S")

    for i, variant in enumerate(variants, start=1):
        print(f"\n  [第 {i} 张]")
        resp = _post_generations({
            "model": MODEL,
            "prompt": (
                #"浓颜系大长腿新疆美女身高192cm，腕线过裆，高鼻梁，大眼睛，性感，18岁，平底鞋，热裤\n"
                # "男生178cm，26岁，ai物理经济学三重大牛\n"
                #"女生和她姐姐都192cm，肤色、脸型、发型、着装要有差异\n"
                # "三人一起登山住帐篷\n"
                "两人是新疆人浓颜系大长腿，真实摄影风格"
                f"{variant}"
            ),
            #"size": "1024x1024",
            # "size": "1536x1024",  #3:2 横图
            #"size": "2048x2048",  #2K 方图
            # "size": "3840x2160",  #4K 横图 (16:9)
            "size": "1536x2752",  #竖屏壁纸 (近 9:16)
            "quality": "high",
            "image": img_data_uris,
        })
        variant_for_filename = variant.replace("：", "_").replace("，", "_").replace(" ", "_")
        save_image_from_response(
            resp,
            f"{variant_for_filename}_{batch_ts}_{i:02d}",
            output_dir=hiking_output_dir,
        )



# ============== 参数速查 ==============
"""
## 参数速查

必填:
  model       固定 "gpt-image-2"
  prompt      描述词,中英文皆可

可选:
  size              WIDTHxHEIGHT, 任意组合。常用:
                      1024x1024  方图
                      1536x1024  3:2 横图
                      2048x2048  2K 方图
                      3840x2160  4K 横图 (16:9)
                      1536x2752  竖屏壁纸 (近 9:16)
  quality           "low" (默认) / "medium" / "high"
                    价格依次递增;high 画质最好,耗时最长。
  n                 生成张数,默认 1。
  response_format   "url" (默认) 返回临时外链,"b64_json" 返回 base64 字节。
  image             URL 数组,最多 6 张,作为参考图 (可选)。
  user              审计用的自定义用户标识 (可选)。

返回:
  {
    "data": [
      {
        "url": "https://.../...",        # response_format=url 时
        "b64_json": "iVBORw0...",        # response_format=b64_json 时
        "revised_prompt": "..."          # 可能没有
      }
    ]
  }

耗时参考:
  low     ~30 秒
  medium  ~1 分钟
  high    ~2 分钟 (大尺寸可到 2.5 分钟)
  建议 HTTP 超时设 300 秒以上。

并发建议:
  客户端并发 2-4 组为宜;任务已在服务端排队,过高并发不会更快。
"""


# ============== 入口 ==============
if __name__ == "__main__":
    print("gpt-image-2 示例")
    print(f"  接口地址: {BASE_URL}")
    print(f"  模型:    {MODEL}")
    print(f"  输出目录: {OUTPUT_DIR.resolve()}")

    example_with_local_images()

    print("\n" + "=" * 60)
    print(" 全部示例已执行完毕")
    print(f" 图片保存在：{OUTPUT_DIR.resolve()}")
    print("=" * 60)
