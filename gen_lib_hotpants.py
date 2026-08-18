"""@xj/new/图书馆特写.jpg 换成这个参考图。

使用图书馆特写.jpg 作为参考图，保持五官、脸型、发型、肤色、身材比例不变，
只把下身裤子改成黑色运动热裤，其他保持不变。
"""

from right_api_draw import generate, image_to_data_url, download_image

ref = image_to_data_url(r"D:\re\xj\new\图书馆特写.jpg")

PROMPT = (
    "保持与参考图完全一致：两个女生的脸型、五官、发型、肤色、身材比例（大长腿）、"
    "上身米色V领长袖针织上衣、"
    "图书馆背景、木桌、书架、光照与色调都不要改变。"
    "唯一改动：下身从米色高腰阔腿裤改成黑色运动热裤（短款、高腰、贴身剪裁，适合运动）。"
    "安全内容：人物必须符合成人形象，服装为时尚运动装，场景为图书馆。"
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
    download_image(url, f"lib_hotpants_{i}.png")