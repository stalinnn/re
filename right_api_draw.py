"""
Right Code 绘图接口 - gpt-image-2-vip 请求示例

接口文档: https://docs.rightapi.ai/docs/rc_draw/
  提交: POST https://www.rightapi.ai/draw/v1/images/generations   (带 /draw 前缀)
  查询: GET  https://www.rightapi.ai/v1/tasks/{task_id}           (站点级，不带 /draw)

该接口是异步的: 提交后立刻返回 task_id, 需要轮询任务查询接口拿最终图片 URL。
"""

from __future__ import annotations

import base64
import mimetypes
import os
import time
from pathlib import Path
from typing import Any, Iterable

import requests

SUBMIT_URL = "https://www.rightapi.ai/draw/v1/images/generations"
TASK_URL = "https://www.rightapi.ai/v1/tasks/{task_id}"

# 密钥从环境变量读取，避免写进代码库
#   PowerShell:  $env:RIGHT_API_KEY = "sk-xxxxx"
#   bash:        export RIGHT_API_KEY="sk-xxxxx"
API_KEY = "sk-52fa81ae83c84bb4a8cc28871739fed1"


class DrawError(RuntimeError):
    """任务失败或响应不符合预期。"""


def image_to_data_url(image_path: str | Path) -> str:
    """将本地图片文件转换为 data URL 格式。
    
    Args:
        image_path: 图片文件路径
        
    Returns:
        data:image/png;base64,... 格式的字符串
        
    Example:
        >>> ref = image_to_data_url("reference.png")
        >>> images = generate("参考这张图...", reference_images=[ref])
    """
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"图片文件不存在: {path}")
    
    # 自动检测 MIME 类型
    mime_type, _ = mimetypes.guess_type(str(path))
    if not mime_type or not mime_type.startswith("image/"):
        mime_type = "image/png"  # 默认
    
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    
    return f"data:{mime_type};base64,{b64}"


def _headers() -> dict[str, str]:
    if not API_KEY:
        raise DrawError("缺少 API Key: 请设置环境变量 RIGHT_API_KEY")
    return {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }


def submit(
    prompt: str,
    *,
    model: str = "gpt-image-2-vip",
    size: str = "1:1",
    image_size: str | None = "1K",
    n: int = 1,
    reference_images: Iterable[str] | None = None,
    timeout: int = 60,
) -> str:
    """提交绘图任务，返回 task_id。

    size:        比例 "1:1" / "16:9" / "9:16" / "4:3"，或像素 "1024x1024"
    image_size:  "1K" / "2K" / "4K"。gpt-image-2-vip 目前官方只剩 1K
    reference_images: 参考图，data URL 列表，如 "data:image/png;base64,...."
    """
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "n": n,
        "size": size,
        # 文档要求请求体固定携带 async: true
        "async": True,
    }
    if image_size:
        payload["imageSize"] = image_size
    if reference_images:
        payload["image"] = list(reference_images)

    resp = requests.post(SUBMIT_URL, headers=_headers(), json=payload, timeout=timeout)
    resp.raise_for_status()
    body = resp.json()

    task_id = body.get("task_id")
    if not task_id:
        raise DrawError(f"提交未返回 task_id: {body}")
    return task_id


def fetch(task_id: str, *, timeout: int = 30) -> dict[str, Any]:
    """查询一次任务状态。"""
    resp = requests.get(TASK_URL.format(task_id=task_id), headers=_headers(), timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def extract_urls(body: dict[str, Any]) -> list[str]:
    """从完成态响应里取图片地址。

    结果按提交时的协议回译: Images 请求返回 {"data": [{"url": ...}]},
    Gemini 请求返回 candidates[].content.parts[].text。
    """
    urls = [item["url"] for item in body.get("data", []) if item.get("url")]
    if urls:
        return urls

    for candidate in body.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            text = part.get("text", "")
            if text.startswith("http"):
                urls.append(text)
    return urls


def wait(
    task_id: str,
    *,
    interval: float = 3.0,
    max_wait: float = 600.0,
    verbose: bool = True,
) -> list[str]:
    """轮询到任务结束，返回图片 URL 列表。

    verbose=False 用于并发批量，避免多个任务的进度输出互相插队。
    """
    deadline = time.monotonic() + max_wait
    last_progress = -1

    while True:
        body = fetch(task_id)
        status = body.get("status")

        if status == "failed":
            raise DrawError(f"任务失败: {body.get('error', {}).get('message', body)}")

        # 完成态响应体不带 status，只有 data / candidates，所以先看结果再看状态
        urls = extract_urls(body)
        if urls:
            return urls
        if status == "completed":
            raise DrawError(f"任务已完成但未解析到图片地址: {body}")

        if time.monotonic() > deadline:
            raise DrawError(f"等待超时 ({max_wait}s), 最后状态: {status}")

        # 只在进度变化时打印，减少重复输出
        progress = body.get("progress", 0)
        if verbose and progress != last_progress:
            print(f"[{status}] progress={progress}%")
            last_progress = progress

        time.sleep(interval)


def generate(prompt: str, **kwargs: Any) -> list[str]:
    """提交 + 轮询的一体化入口。"""
    task_id = submit(prompt, **kwargs)
    print(f"task_id = {task_id}")
    return wait(task_id)


def download_image(url: str, save_path: str | Path, *, timeout: int = 60) -> Path:
    """下载图片到本地。
    
    Args:
        url: 图片 URL
        save_path: 保存路径，例如 "output.png" 或 "results/image_001.png"
        timeout: 下载超时时间（秒）
        
    Returns:
        保存后的文件路径（Path 对象）
        
    Example:
        >>> images = generate("橘猫宇航员")
        >>> for i, url in enumerate(images):
        ...     download_image(url, f"result_{i}.png")
    """
    path = Path(save_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    resp = requests.get(url, timeout=timeout, stream=True)
    resp.raise_for_status()
    
    with open(path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    
    print(f"已保存: {path.absolute()}")
    return path


if __name__ == "__main__":
    # 示例1：纯文生图
    images = generate(
        "一只戴着宇航头盔的橘猫，电影级光影，浅景深",
        model="gpt-image-2-vip",
        size="1:1",
        image_size="1K",
    )
    for i, url in enumerate(images):
        print(url)
        download_image(url, f"output_{i}.png")
    
    # # 示例2：带参考图的文生图
    # ref = image_to_data_url("D:\\re\\result_0.png")
    # images = generate(
    #     "着装、脸型、身高不要变，两个女生身高192,大长腿，完美比例"
    #     "生成日常图片，场景为街道"
    #     "朝前看，登山",
    #     model="gpt-image-2-vip",
    #     size="9:16",
    #     image_size="1K",
    #     reference_images=[ref]
    # )
    # for i, url in enumerate(images):
    #     print(url)
    #     download_image(url, f"test_image.png")