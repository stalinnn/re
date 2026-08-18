"""把 4K 输出压成可读的小图: 整图预览 + 右侧资本循环图特写。

Read 工具对二进制有 ~32KB 上限, 所以按质量逐档降压到阈值以下。
"""

from pathlib import Path

from PIL import Image

LIMIT = 30_000
CROP = (0.56, 0.51, 0.82, 0.72)  # 循环图所在的归一化区域


def save_small(im: Image.Image, out: Path, side: int) -> None:
    scale = side / max(im.size)
    small = im.convert("RGB").resize(
        (max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS
    )
    for q in (80, 70, 60, 50, 40, 32, 25):
        small.save(out, format="JPEG", quality=q, optimize=True)
        if out.stat().st_size <= LIMIT:
            break
    print(f"  {out.name} {small.size[0]}x{small.size[1]} q{q} {out.stat().st_size / 1024:.0f}KB")


for src in sorted(Path(".").glob("v13_*.png")):
    with Image.open(src) as im:
        print(f"{src.name} {im.size[0]}x{im.size[1]}")
        save_small(im, Path(f"_p_{src.stem}.jpg"), 560)

        w, h = im.size
        box = (int(w * CROP[0]), int(h * CROP[1]), int(w * CROP[2]), int(h * CROP[3]))
        save_small(im.crop(box), Path(f"_m_{src.stem}.jpg"), 520)