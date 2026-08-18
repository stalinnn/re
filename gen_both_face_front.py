"""两个女生都朝前看。

使用上次生成的 face_front_0.png 作为参考图。
保持五官、身材、着装、场景完全不变，只把头部转正直视镜头。
"""

from right_api_draw import generate, image_to_data_url, download_image

ref = image_to_data_url(r"D:\re\face_front_0.png")

PROMPT = (
    "保持与参考图完全一致：两个女生的脸型、五官、发型、肤色、身材比例、"
    "着装（深灰短袖T恤、灰色运动短裤、白色运动鞋、背包、登山杖）、"
    "街道登山场景、光照与色调都不要改变。"
    "唯一改动：两人的头都正对镜头，脸完全朝前，双眼直视镜头，"
    "不要侧脸、不要低头、不要转头。"
    "写实摄影风格，全身竖构图。"
)

images = generate(
    PROMPT,
    model="gpt-image-2-vip",
    size="9:16",
    image_size="1K",
    reference_images=[ref],
)

for i, url in enumerate(images):
    print(url)
    download_image(url, f"both_face_front_{i}.png")