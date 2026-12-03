"""Рисует иконки котика для трея (запуск: python tools/make_icons.py, нужен Pillow).

Рисуем сами, чтобы не зависеть от чужих логотипов и их правил использования.
Состояния: idle (агент ждёт репозиторий), ok (спит), warn (насторожился), error (мяукает).
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

S = 512
FUR, DARK = (244, 162, 89), (60, 40, 25)
EAR_IN, PINK, WHITE = (255, 190, 190), (230, 120, 130), (255, 255, 255)
BADGE = {"ok": (63, 185, 80), "warn": (242, 192, 55), "error": (229, 83, 75), "idle": (140, 140, 140)}
OUT = Path(__file__).resolve().parent.parent / "src" / "gitcat" / "assets"


def mirror(points):
    return [(S - x, y) for x, y in points]


def draw_cat(state: str) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    line = 16

    ear_l = [(80, 240), (100, 50), (240, 185)]
    ear_r = mirror(ear_l)
    for ear in (ear_l, ear_r):
        d.polygon(ear, fill=FUR, outline=DARK, width=line)
    for ear in ([(125, 205), (132, 118), (198, 188)], mirror([(125, 205), (132, 118), (198, 188)])):
        d.polygon(ear, fill=EAR_IN)

    d.ellipse([62, 160, 450, 460], fill=FUR, outline=DARK, width=line)

    ex_l, ex_r, ey = 180, 332, 305
    if state in ("ok", "idle"):                        # закрытые глаза: спит
        for cx in (ex_l, ex_r):
            d.arc([cx - 40, ey - 30, cx + 40, ey + 30], 20, 160, fill=DARK, width=18)
    else:                                              # открытые глаза
        r = 44 if state == "error" else 38
        for cx in (ex_l, ex_r):
            d.ellipse([cx - r, ey - r, cx + r, ey + r], fill=WHITE, outline=DARK, width=12)
            pr = 20 if state == "error" else 16
            d.ellipse([cx - pr, ey - pr, cx + pr, ey + pr], fill=DARK)

    d.polygon([(232, 350), (280, 350), (256, 380)], fill=PINK)
    if state == "error":                               # мяукает: открытый рот
        d.ellipse([222, 384, 290, 450], fill=DARK)
        d.ellipse([234, 416, 278, 448], fill=PINK)
    else:
        d.arc([218, 372, 256, 410], 0, 180, fill=DARK, width=12)
        d.arc([256, 372, 294, 410], 0, 180, fill=DARK, width=12)

    for left in ([(150, 345), (30, 322)], [(150, 368), (30, 372)], [(156, 390), (44, 428)]):
        d.line(left, fill=DARK, width=9)
        d.line(mirror(left), fill=DARK, width=9)

    if state == "idle":                                # без цвета: котик «серый»
        gray = ImageEnhance.Color(img.convert("RGB")).enhance(0.0).convert("RGBA")
        gray.putalpha(img.getchannel("A"))
        img = gray
        d = ImageDraw.Draw(img)

    cx, cy = 398, 398                                  # значок состояния
    d.ellipse([cx - 104, cy - 104, cx + 104, cy + 104], fill=WHITE)
    d.ellipse([cx - 90, cy - 90, cx + 90, cy + 90], fill=BADGE[state])
    if state == "ok":
        d.line([(cx - 44, cy + 4), (cx - 12, cy + 38), (cx + 46, cy - 36)], fill=WHITE, width=24, joint="curve")
    elif state in ("warn", "error"):
        color = DARK if state == "warn" else WHITE
        d.rounded_rectangle([cx - 12, cy - 54, cx + 12, cy + 16], radius=10, fill=color)
        d.ellipse([cx - 14, cy + 32, cx + 14, cy + 60], fill=color)
    else:
        for dx in (-40, 0, 40):
            d.ellipse([cx + dx - 14, cy - 14, cx + dx + 14, cy + 14], fill=WHITE)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for state in BADGE:
        big = draw_cat(state)
        for size in (128, 32):
            big.resize((size, size), Image.LANCZOS).save(OUT / f"cat_{state}_{size}.png")
    print("Иконки сохранены в", OUT)


if __name__ == "__main__":
    main()
