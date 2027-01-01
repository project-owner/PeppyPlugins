import math
import os
from PIL import Image, ImageDraw

SIZE = 100
SCALE = 4
W = SIZE * SCALE
H = SIZE * SCALE

def radial_gradient(c_center, c_edge):
    img = Image.new("RGBA", (W, H))
    px = img.load()
    cx, cy = W / 2.0, H / 2.0
    max_d = math.hypot(cx, cy)
    for y in range(H):
        for x in range(W):
            t = min(1.0, math.hypot(x - cx, y - cy) / max_d)
            r = int(c_center[0] + (c_edge[0] - c_center[0]) * t)
            g = int(c_center[1] + (c_edge[1] - c_center[1]) * t)
            b = int(c_center[2] + (c_edge[2] - c_center[2]) * t)
            px[x, y] = (r, g, b, 255)
    return img

def diagonal_gradient(c_tl, c_br):
    img = Image.new("RGBA", (W, H))
    px = img.load()
    denom = float((W - 1) + (H - 1))
    for y in range(H):
        for x in range(W):
            t = (x + y) / denom
            r = int(c_tl[0] + (c_br[0] - c_tl[0]) * t)
            g = int(c_tl[1] + (c_br[1] - c_tl[1]) * t)
            b = int(c_tl[2] + (c_br[2] - c_tl[2]) * t)
            px[x, y] = (r, g, b, 255)
    return img

def draw_clock():
    img = diagonal_gradient((44, 82, 132), (12, 22, 46))
    d = ImageDraw.Draw(img)
    cx, cy, r = W // 2, H // 2, 145
    d.ellipse((cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12), fill=(245, 180, 65))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(18, 30, 52))
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        r1 = r - 24 if i % 3 == 0 else r - 14
        r2 = r - 6
        w = 6 if i % 3 == 0 else 3
        col = (255, 215, 110) if i % 3 == 0 else (160, 195, 235)
        d.line((cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                cx + math.cos(ang) * r2, cy + math.sin(ang) * r2), fill=col, width=w)
    h_ang = math.radians(-150)
    m_ang = math.radians(-30)
    s_ang = math.radians(135)
    d.line((cx, cy, cx + math.cos(h_ang) * 78, cy + math.sin(h_ang) * 78), fill=(255, 255, 255), width=11)
    d.line((cx, cy, cx + math.cos(m_ang) * 112, cy + math.sin(m_ang) * 112), fill=(95, 210, 255), width=8)
    d.line((cx - math.cos(s_ang) * 24, cy - math.sin(s_ang) * 24,
            cx + math.cos(s_ang) * 120, cy + math.sin(s_ang) * 120), fill=(255, 95, 95), width=4)
    d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=(245, 180, 65))
    return img

def draw_logo():
    img = diagonal_gradient((68, 48, 128), (16, 12, 36))
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    d.ellipse((cx - 140, cy - 140, cx + 140, cy + 140), fill=(25, 25, 32), outline=(135, 115, 235), width=6)
    for rg in (118, 98, 78):
        d.ellipse((cx - rg, cy - rg, cx + rg, cy + rg), outline=(58, 58, 78), width=3)
    d.ellipse((cx - 52, cy - 52, cx + 52, cy + 52), fill=(255, 165, 45))
    d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(20, 20, 28))
    d.ellipse((cx + 42, cy + 52, cx + 82, cy + 82), fill=(90, 235, 195))
    d.rectangle((cx + 72, cy - 45, cx + 82, cy + 68), fill=(90, 235, 195))
    d.polygon(((cx + 72, cy - 45), (cx + 115, cy - 28), (cx + 115, cy - 10), (cx + 72, cy - 27)), fill=(90, 235, 195))
    return img

def draw_slideshow():
    img = diagonal_gradient((34, 110, 138), (12, 32, 48))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((55, 65, 315, 275), radius=18, fill=(245, 195, 90))
    d.rounded_rectangle((85, 95, 345, 315), radius=18, fill=(250, 252, 255))
    d.rounded_rectangle((101, 111, 329, 275), radius=10, fill=(65, 175, 240))
    d.ellipse((255, 130, 297, 172), fill=(255, 225, 85))
    d.polygon(((101, 275), (185, 175), (255, 275)), fill=(46, 135, 95))
    d.polygon(((180, 275), (255, 195), (329, 275)), fill=(32, 105, 75))
    return img

def draw_peppymeter():
    img = diagonal_gradient((76, 48, 34), (20, 13, 10))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((36, 68, 364, 332), radius=26, fill=(252, 232, 185), outline=(215, 155, 65), width=8)
    cx, cy, r = W // 2, 295, 175
    d.arc((cx - r, cy - r, cx + r, cy + r), start=215, end=300, fill=(45, 45, 45), width=13)
    d.arc((cx - r, cy - r, cx + r, cy + r), start=300, end=325, fill=(220, 45, 45), width=15)
    n_ang = math.radians(286)
    needle_len = r + 14
    d.line((cx, cy, cx + math.cos(n_ang) * needle_len, cy + math.sin(n_ang) * needle_len), fill=(225, 40, 40), width=7)
    d.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=(40, 35, 35))
    return img

def draw_peppyweather():
    img = diagonal_gradient((52, 155, 245), (16, 62, 145))
    d = ImageDraw.Draw(img)
    d.ellipse((195, 65, 315, 185), fill=(255, 210, 55))
    for i in range(12):
        ang = math.radians(i * 30)
        d.line((255 + math.cos(ang) * 70, 125 + math.sin(ang) * 70,
                255 + math.cos(ang) * 88, 125 + math.sin(ang) * 88), fill=(255, 225, 95), width=6)
    white = (255, 255, 255)
    d.ellipse((75, 165, 175, 255), fill=white)
    d.ellipse((135, 135, 255, 245), fill=white)
    d.ellipse((215, 165, 315, 255), fill=white)
    d.rounded_rectangle((105, 195, 285, 255), radius=25, fill=white)
    for rx in (135, 195, 255):
        d.line((rx, 275, rx - 14, 315), fill=(125, 225, 255), width=7)
    return img

def draw_spectrum():
    img = diagonal_gradient((34, 44, 82), (10, 13, 28))
    d = ImageDraw.Draw(img)
    heights = (75, 125, 175, 145, 205, 165, 110, 190, 135, 90)
    bar_w = 24
    gap = 10
    start_x = (W - (len(heights) * bar_w + (len(heights) - 1) * gap)) // 2
    base_y = 335
    for idx, bh in enumerate(heights):
        x0 = start_x + idx * (bar_w + gap)
        segs = bh // 18
        for s in range(segs):
            y1 = base_y - s * 18
            y0 = y1 - 13
            ratio = s / 11.0
            if ratio < 0.55:
                col = (55, 230, 135)
            elif ratio < 0.8:
                col = (250, 210, 55)
            else:
                col = (255, 75, 85)
            d.rounded_rectangle((x0, y0, x0 + bar_w, y1), radius=4, fill=col)
        cap_y = base_y - segs * 18 - 10
        d.rounded_rectangle((x0, cap_y, x0 + bar_w, cap_y + 7), radius=3, fill=(255, 255, 255))
    return img

def draw_lyrics():
    img = diagonal_gradient((135, 56, 172), (38, 16, 62))
    d = ImageDraw.Draw(img)
    lines = (
        (56, 105, 178, (255, 255, 255)),
        (56, 150, 148, (220, 185, 245)),
        (56, 195, 192, (255, 215, 95)),
        (56, 240, 136, (220, 185, 245)),
        (56, 285, 166, (220, 185, 245)),
    )
    for x, y, lw, col in lines:
        d.rounded_rectangle((x, y, x + lw, y + 16), radius=8, fill=col)
    d.ellipse((274, 248, 324, 288), fill=(80, 240, 225))
    d.rectangle((311, 138, 324, 271), fill=(80, 240, 225))
    d.polygon(((311, 138), (354, 155), (354, 177), (311, 160)), fill=(80, 240, 225))
    return img
def draw_pexels():
    img = diagonal_gradient((22, 162, 136), (8, 52, 48))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((135, 84, 235, 128), radius=14, fill=(225, 232, 238))
    d.rounded_rectangle((55, 115, 345, 305), radius=28, fill=(245, 248, 250))
    d.ellipse((288, 136, 316, 164), fill=(255, 95, 85))
    cx, cy = 200, 212
    d.ellipse((cx - 68, cy - 68, cx + 68, cy + 68), fill=(24, 34, 44))
    d.ellipse((cx - 48, cy - 48, cx + 48, cy + 48), fill=(35, 165, 145))
    d.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill=(16, 26, 36))
    d.ellipse((cx - 14, cy - 18, cx - 2, cy - 6), fill=(210, 250, 245))
    return img

def draw_monitor():
    img = diagonal_gradient((28, 74, 88), (8, 20, 28))
    d = ImageDraw.Draw(img)
    pts = ((35, 215), (105, 215), (132, 155), (160, 285), (195, 95), (228, 265), (255, 185), (285, 215), (365, 215))
    d.line(pts, fill=(55, 245, 155), width=10, joint="curve")
    d.rounded_rectangle((55, 315, 345, 338), radius=8, fill=(28, 65, 72))
    d.rounded_rectangle((55, 315, 255, 338), radius=8, fill=(65, 215, 255))
    return img

def draw_horoscope():
    img = radial_gradient((78, 48, 162), (14, 10, 42))
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    d.ellipse((cx - 135, cy - 135, cx + 135, cy + 135), outline=(245, 200, 85), width=5)
    d.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), outline=(150, 130, 235), width=3)
    pts = list()
    for i in range(16):
        ang = math.radians(i * 22.5 - 90)
        rad = 115 if i % 2 == 0 else 44
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    d.polygon(pts, fill=(255, 210, 75))
    d.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill=(95, 65, 185))
    for sx, sy, sr in ((75, 75, 8), (325, 85, 10), (80, 315, 9), (320, 315, 7)):
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 245, 195))
    return img

def draw_stock():
    img = diagonal_gradient((30, 72, 62), (9, 20, 18))
    d = ImageDraw.Draw(img)

    pts = ((75, 230), (155, 165), (230, 185), (318, 95))
    d.line(pts, fill=(255, 215, 75), width=10, joint="curve")
    d.polygon(((332, 78), (292, 88), (324, 118)), fill=(255, 215, 75))

    bars = (
        (80, 118, 285, 345, (55, 225, 135)),
        (148, 186, 250, 345, (55, 225, 135)),
        (216, 254, 268, 345, (240, 85, 85)),
        (284, 322, 205, 345, (55, 225, 135)),
    )
    for x0, x1, top, bot, col in bars:
        d.rounded_rectangle((x0, top, x1, bot), radius=7, fill=col)

    return img

def draw_news():
    img = diagonal_gradient((198, 58, 52), (82, 18, 20))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((58, 62, 342, 338), radius=22, fill=(248, 249, 251))
    d.rounded_rectangle((80, 82, 320, 134), radius=10, fill=(210, 48, 42))
    d.rounded_rectangle((80, 152, 186, 252), radius=8, fill=(65, 145, 215))
    for ly in (156, 184, 212, 240):
        d.rounded_rectangle((202, ly, 320, ly + 14), radius=6, fill=(130, 140, 155))
    for ly in (268, 296):
        d.rounded_rectangle((80, ly, 320, ly + 14), radius=6, fill=(160, 168, 180))
    return img

def draw_random():
    img = diagonal_gradient((54, 62, 88), (14, 17, 28))
    d = ImageDraw.Draw(img)
    tiles = (
        ((58, 58, 188, 188), (255, 105, 97)),
        ((212, 58, 342, 188), (72, 195, 245)),
        ((58, 212, 188, 342), (85, 220, 145)),
        ((212, 212, 342, 342), (255, 195, 70)),
    )
    for box, col in tiles:
        d.rounded_rectangle(box, radius=20, fill=col)
    return img

GENERATORS = {
    "clock": draw_clock,
    "logo": draw_logo,
    "slideshow": draw_slideshow,
    "peppymeter": draw_peppymeter,
    "peppyweather": draw_peppyweather,
    "spectrum": draw_spectrum,
    "lyrics": draw_lyrics,
    "pexels": draw_pexels,
    "monitor": draw_monitor,
    "horoscope": draw_horoscope,
    "stock": draw_stock,
    "news": draw_news,
    "random": draw_random,
}
def draw_sudoku():
    img = diagonal_gradient((38, 86, 145), (12, 26, 52))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((64, 64, 336, 336), radius=18, fill=(245, 248, 252))
    cell = 252 // 3
    for i in range(1, 3):
        p = 74 + i * cell
        d.line((p, 74, p, 326), fill=(38, 86, 145), width=6)
        d.line((74, p, 326, p), fill=(38, 86, 145), width=6)
    highlights = ((0, 0, (255, 195, 65)), (1, 1, (75, 195, 240)), (2, 2, (85, 215, 145)))
    for r, c, col in highlights:
        x0, y0 = 82 + c * cell, 82 + r * cell
        d.rounded_rectangle((x0, y0, x0 + cell - 16, y0 + cell - 16), radius=10, fill=col)
    return img

def draw_puzzle():
    img = diagonal_gradient((26, 132, 118), (10, 44, 46))
    d = ImageDraw.Draw(img)
    colors = ((255, 110, 95), (75, 195, 245), (255, 200, 70))
    coords = ((64, 64), (206, 64), (64, 206))
    for idx, (x0, y0) in enumerate(coords):
        d.rounded_rectangle((x0, y0, x0 + 130, y0 + 130), radius=18, fill=colors[idx])
    d.rounded_rectangle((206, 206, 336, 336), radius=18, outline=(120, 210, 195), width=5)
    return img

def draw_blackjack():
    img = diagonal_gradient((24, 112, 68), (10, 42, 28))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((78, 72, 242, 292), radius=20, fill=(235, 240, 245))
    d.rounded_rectangle((158, 108, 322, 328), radius=20, fill=(255, 255, 255), outline=(30, 30, 35), width=4)
    cx, cy = 240, 218
    d.polygon(((cx, cy - 48), (cx + 38, cy), (cx, cy + 48), (cx - 38, cy)), fill=(215, 42, 48))
    return img

def draw_chesspuzzles():
    img = diagonal_gradient((82, 58, 138), (22, 16, 44))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((64, 64, 336, 336), radius=20, fill=(235, 228, 245))
    sq = 252 // 4
    for r in range(4):
        for c in range(4):
            col = (245, 242, 250) if (r + c) % 2 == 0 else (74, 54, 125)
            x0, y0 = 74 + c * sq, 74 + r * sq
            d.rectangle((x0, y0, x0 + sq, y0 + sq), fill=col)
    d.ellipse((156, 146, 244, 234), fill=(255, 200, 65), outline=(35, 25, 65), width=6)
    return img

def draw_minesweeper():
    img = diagonal_gradient((64, 72, 92), (18, 22, 32))
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    for deg in range(0, 180, 45):
        ang = math.radians(deg)
        d.line((cx - math.cos(ang) * 115, cy - math.sin(ang) * 115,
                cx + math.cos(ang) * 115, cy + math.sin(ang) * 115), fill=(215, 225, 235), width=14)
    d.ellipse((cx - 74, cy - 74, cx + 74, cy + 74), fill=(30, 34, 44), outline=(255, 95, 85), width=8)
    d.ellipse((cx - 34, cy - 38, cx - 10, cy - 14), fill=(255, 255, 255))
    return img

def draw_trivia():
    img = diagonal_gradient((185, 78, 42), (72, 24, 18))
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    d.ellipse((cx - 125, cy - 125, cx + 125, cy + 125), fill=(255, 210, 70))
    d.arc((cx - 52, cy - 82, cx + 52, cy + 12), start=190, end=65, fill=(48, 24, 18), width=22)
    d.line((cx + 8, cy + 6, cx + 8, cy + 46), fill=(48, 24, 18), width=22)
    d.ellipse((cx - 12, cy + 64, cx + 24, cy + 100), fill=(48, 24, 18))
    return img

GAME_GENERATORS = {
    "sudoku": draw_sudoku,
    "puzzle": draw_puzzle,
    "blackjack": draw_blackjack,
    "chesspuzzles": draw_chesspuzzles,
    "minesweeper": draw_minesweeper,
    "trivia": draw_trivia,
}

def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    peppy_root = os.path.join(os.path.dirname(repo_root), "Peppy")

    batches = (
        ("screensavers", "screensaver", GENERATORS),
        ("games", "game", GAME_GENERATORS),
    )

    for repo_cat, local_cat, gen_map in batches:
        plugins_dir = os.path.join(repo_root, repo_cat)
        peppy_dir = os.path.join(peppy_root, local_cat)
        for pid, fn in gen_map.items():
            hi_res = fn()
            icon = hi_res.resize((SIZE, SIZE), Image.Resampling.LANCZOS)

            repo_target = os.path.join(plugins_dir, pid)
            if os.path.isdir(repo_target):
                repo_out = os.path.join(repo_target, "plugin.png")
                icon.save(repo_out, "PNG")
                print(f"Saved {repo_out}")

            local_target = os.path.join(peppy_dir, pid)
            if os.path.isdir(local_target):
                out_path = os.path.join(local_target, "plugin.png")
                icon.save(out_path, "PNG")
                print(f"Saved {out_path}")

if __name__ == "__main__":
    main()
