"""@xj/new/图书馆特写.jpg 脸部采用这个，但表情眼神可以变一下。

使用图书馆特写.jpg 作为参考图，保持五官、脸型、发型、肤色、身材比例不变，
只把眼神/表情稍微调整（更温柔/清冷/自信/温柔微笑等，根据提示词调整）。
"""

from right_api_draw import generate, image_to_data_url, download_image

ref = image_to_data_url(r"D:\re\xj\new\图书馆特写.jpg")

PROMPT = (
    "保持与参考图完全一致：两个女生的脸型、五官、发型、肤色、身材比例、"
    "着装（米色V领长袖上衣、米色高腰直筒裤、浅色平底鞋）、"
    "图书馆背景、木桌、书架、光照与色调都不要改变。"
    "唯一改动：表情眼神可以调整为温柔清冷/自信/温柔微笑/轻咬嘴唇等（根据提示词），"
    "但五官结构、脸型轮廓必须完全匹配参考图。"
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
    download_image(url, f"lib_face_{i}.png")