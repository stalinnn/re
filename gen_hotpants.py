"""test_image.png 参考图，把运动短裤改成运动热裤。"""

from right_api_draw import generate, image_to_data_url, download_image

ref = image_to_data_url(r"D:\re\test_image.png")

PROMPT = (
    "保持与参考图完全一致：两个女生的脸型、五官、发型、肤色、身材比例（192cm大长腿）、"
    "上身深灰短袖T恤、背包、登山杖、白色运动鞋、"
    "街道登山场景、光照与色调都不要改变。"
    "唯一改动：下身从运动短裤改成黑色运动热裤（短款、高腰、贴身剪裁，适合登山运动）。"
    "写实摄影风格，全身竖构图，健康运动氛围。"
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
    download_image(url, f"hotpants_{i}.png")