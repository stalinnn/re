"""校徽(顶部 1898 印章)区域特写 + 候选整图拼版。

Read 工具对二进制有 ~32KB 上限, 所以逐档降质压到阈值以下。
判断"那圈字是不是乱码"需要分辨率, 因此特写单独出图, 不并进拼版。
"""

from pathlib import Path

from PIL import Image

LIMIT = 30_000
SEAL = (0.34, 0.04, 0.66, 0.28)  # 校徽+1898 所在的归一化区域

GPT2 = [
    Path(f"_t_gpt2_{t}.png")
    for t in ("imgsize4K", "px4096", "px3072", "imgsize2K")
]
NB = [Path("v12b_pro_4k.png"), Path("v12b_pro_2k.png"), Path("v12b_nb2_4k.png")]


def compress(im: Image.Image, out: Path, side: int) -> None:
    scale = side / max(im.size)
    small = im.convert("RGB").resize(
        (max(1, int(im.width * scale)), max(1, int(im.height * scale))),
        Image.LANCZOS,
    )
    for q in (85, 75, 65, 55, 45, 35, 28, 22):
        small.save(out, format="JPEG", quality=q, optimize=True)
        if out.stat().st_size <= LIMIT:
            break
    print(f"  {out.name} {small.size[0]}x{small.size[1]} q{q} "
          f"{out.stat().st_size / 1024:.0f}KB")


def crop_norm(im: Image.Image, box: tuple[float, float, float, float]) -> Image.Image:
    w, h = im.size
    return im.crop((int(w * box[0]), int(h * box[1]),
                    int(w * box[2]), int(h * box[3])))


if __name__ == "__main__":
    for src in [*NB, *GPT2, Path("v12_auto_b.png")]:
        if not src.exists():
            print(f"{src.name} 不存在, 跳过")
            continue
        with Image.open(src) as im:
            print(f"{src.name} {im.size[0]}x{im.size[1]}")
            compress(crop_norm(im, SEAL), Path(f"_s_{src.stem}.jpg"), 640)