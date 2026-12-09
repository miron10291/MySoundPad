from PIL import Image, ImageDraw

# Зелёно-тёмный стиль в духе темы "Полночь"
BG_TOP = (14, 26, 30)        # #0e1a1e
BG_BOTTOM = (11, 59, 54)     # #0b3b36
OUTLINE = (45, 212, 191)     # #2dd4bf
BAR_TOP = (94, 234, 212)     # #5eead4
BAR_BOTTOM = (38, 179, 158)  # #26b39e

def make_icon(size=256):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    radius = int(size * 0.22)

    # Вертикальный градиент фона
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bg)
    for y in range(size):
        t = y / size
        r = int(BG_TOP[0] + t * (BG_BOTTOM[0] - BG_TOP[0]))
        g = int(BG_TOP[1] + t * (BG_BOTTOM[1] - BG_TOP[1]))
        b = int(BG_TOP[2] + t * (BG_BOTTOM[2] - BG_TOP[2]))
        bd.line([(0, y), (size, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size-1, size-1], radius=radius, fill=255)
    img.paste(bg, (0, 0), mask)

    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, size-3, size-3], radius=radius-2,
                        outline=OUTLINE + (255,), width=max(2, size//64))

    # Главный логотип: пять столбиков эквалайзера
    bars, bar_w, gap = 5, int(size * 0.09), int(size * 0.055)
    total = bars * bar_w + (bars - 1) * gap
    start_x = (size - total) // 2
    bottom = int(size * 0.78)
    heights = [0.35, 0.6, 0.85, 0.55, 0.75]
    for i, h in enumerate(heights):
        x0 = start_x + i * (bar_w + gap)
        x1 = x0 + bar_w
        y1 = bottom
        y0 = int(bottom - size * 0.5 * h)
        cap_rad = bar_w
        for yy in range(y0, y1):
            t = (yy - y0) / max(1, (y1 - y0))
            r = int(BAR_TOP[0] + t * (BAR_BOTTOM[0] - BAR_TOP[0]))
            g = int(BAR_TOP[1] + t * (BAR_BOTTOM[1] - BAR_TOP[1]))
            b = int(BAR_TOP[2] + t * (BAR_BOTTOM[2] - BAR_TOP[2]))
            d.line([(x0, yy), (x1, yy)], fill=(r, g, b, 255))
        d.ellipse([x0, y0 - bar_w // 2, x1, y0 + bar_w // 2], fill=BAR_TOP + (255,))
    return img

if __name__ == "__main__":
    img = make_icon(256)
    img.save("icon.png")
    img.save("icon.ico", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    print("Иконка создана: icon.ico и icon.png")