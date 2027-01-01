import math
import os
from PIL import Image, ImageDraw

SIZE = 100
SCALE = 4
W = SIZE * SCALE
H = SIZE * SCALE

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
    colors = (
        (255, 110, 95),   # Top-left: coral red
        (75, 195, 245),   # Top-right: sky blue
        (255, 200, 70),   # Bottom-left: warm gold
        (72, 225, 168),   # Bottom-right: bright mint green
    )
    coords = ((64, 64), (206, 64), (64, 206), (206, 206))
    for idx, (x0, y0) in enumerate(coords):
        d.rounded_rectangle((x0, y0, x0 + 130, y0 + 130), radius=18, fill=colors[idx])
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
    ink = (48, 24, 18)
    d.ellipse((cx - 128, cy - 128, cx + 128, cy + 128), fill=(255, 210, 70))

    pts = list()
    arc_cx, arc_cy, arc_r = cx, cy - 42, 46
    for deg in range(195, 396, 1):
        rad = math.radians(deg)
        pts.append((arc_cx + math.cos(rad) * arc_r, arc_cy + math.sin(rad) * arc_r))

    # Smooth cubic Bezier transition from end of arc into vertical stem
    p0 = pts[-1]
    p1 = (arc_cx + 38, arc_cy + 34)
    p2 = (cx, cy + 4)
    p3 = (cx, cy + 38)
    for i in range(1, 51):
        t = i / 50.0
        mt = 1.0 - t
        bx = (mt ** 3) * p0[0] + 3 * (mt ** 2) * t * p1[0] + 3 * mt * (t ** 2) * p2[0] + (t ** 3) * p3[0]
        by = (mt ** 3) * p0[1] + 3 * (mt ** 2) * t * p1[1] + 3 * mt * (t ** 2) * p2[1] + (t ** 3) * p3[1]
        pts.append((bx, by))

    stroke = 24
    half = stroke // 2
    for px, py in pts:
        d.ellipse((px - half, py - half, px + half, py + half), fill=ink)

    dot_r = 14
    d.ellipse((cx - dot_r, cy + 74 - dot_r, cx + dot_r, cy + 74 + dot_r), fill=ink)
    return img

GENERATORS = {
    "sudoku": draw_sudoku,
    "puzzle": draw_puzzle,
    "blackjack": draw_blackjack,
    "chesspuzzles": draw_chesspuzzles,
    "minesweeper": draw_minesweeper,
    "trivia": draw_trivia,
}

def main():
    plugins_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(plugins_dir)
    peppy_dir = os.path.join(os.path.dirname(repo_root), "Peppy", "game")

    for pid, fn in GENERATORS.items():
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
