"""Вырезает котика для панели задач из картинки tools/source/cats.jpg (три силуэта слева направо:
лежит, насторожился, сидит и мяукает) в прозрачные PNG. Запуск: python tools/make_pet.py (нужны Pillow, numpy).

К чёрному силуэту добавляется тонкая светлая обводка: иначе на тёмной панели задач его не видно.
Размер файлов рассчитан на экраны с масштабом 200%: в программе их показывают вдвое меньше."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source" / "cats.jpg"
OUT = HERE.parent / "src" / "gitcat" / "assets"
NAMES = ["sleep", "alert", "meow"]
SCALE = 0.7          # исходник -> файл; в программе файл показывают в половину размера
GAP = 40             # столбцы пустоты между котиками (px исходника)
HALO = 7             # толщина обводки (px исходника)
HALO_COLOR = (245, 245, 245)


def split_groups(dark: np.ndarray) -> list:
    cols = dark.any(axis=0)
    runs, start = [], None
    for x, v in enumerate(cols):
        if v and start is None:
            start = x
        if not v and start is not None:
            runs.append([start, x - 1])
            start = None
    if start is not None:
        runs.append([start, len(cols) - 1])
    groups = [runs[0]]
    for a, b in runs[1:]:
        if a - groups[-1][1] < GAP:
            groups[-1][1] = b
        else:
            groups.append([a, b])
    return groups


def cut(img: Image.Image, box: tuple) -> Image.Image:
    pad = HALO + 4
    x0, y0, x1, y1 = box
    # снизу без запаса: лапы должны лежать ровно на нижней кромке файла (= верхней кромке панели задач)
    crop = img.crop((x0 - pad, y0 - pad, x1 + pad + 1, y1 + 2)).convert("L")
    raw = 255 - np.array(crop, dtype=np.float32)                  # тёмное = непрозрачное
    alpha = np.clip((raw - 30) * 255 / 195, 0, 255).astype(np.uint8)  # убираем шум JPEG на белом
    a = Image.fromarray(alpha, "L")
    halo = a
    for _ in range(HALO):
        halo = halo.filter(ImageFilter.MaxFilter(3))
    halo = halo.filter(ImageFilter.GaussianBlur(1.2))
    layer_halo = Image.new("RGBA", a.size, HALO_COLOR + (0,))
    layer_halo.putalpha(halo)
    layer_cat = Image.new("RGBA", a.size, (0, 0, 0, 0))
    layer_cat.putalpha(a)
    out = Image.alpha_composite(layer_halo, layer_cat)
    size = (round(out.width * SCALE), round(out.height * SCALE))
    return out.resize(size, Image.LANCZOS)


def main() -> None:
    img = Image.open(SOURCE).convert("RGB")
    dark = np.array(img.convert("L")) < 128
    groups = split_groups(dark)
    assert len(groups) == len(NAMES), f"ожидалось {len(NAMES)} котика, найдено {len(groups)}"
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (x0, x1) in zip(NAMES, groups):
        ys = np.where(dark[:, x0:x1 + 1].any(axis=1))[0]
        pet = cut(img, (x0, int(ys.min()), x1, int(ys.max())))
        pet.save(OUT / f"pet_{name}.png")
        print(name, pet.size)


if __name__ == "__main__":
    main()
