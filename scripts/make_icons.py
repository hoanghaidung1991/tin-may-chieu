"""Vẽ icon app (PNG) bằng Python thuần, không cần thư viện ngoài. Chạy: python scripts/make_icons.py"""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "site" / "icons"

NAVY = (15, 23, 42)
BODY = (226, 232, 240)
AMBER = (245, 158, 11)
DARK = (30, 41, 59)


def rrect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def circle(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def beam(x, y):
    # Chùm sáng hình thang toả lên phía trên bên phải từ ống kính
    if y > 250 or y < 60:
        return False
    t = (250 - y) / 190  # 0 ở ống kính, 1 ở trên cùng
    left = 150 - 10 * t + 60 * t
    right = 205 + 230 * t
    return left <= x <= right


def shade(x, y, maskable):
    """Màu (r,g,b,a) tại toạ độ trên lưới 512, hoặc None nếu trong suốt."""
    if maskable:
        bg = True
        x, y = 256 + (x - 256) / 0.78, 256 + (y - 256) / 0.78  # thu nhỏ vào vùng an toàn
    else:
        bg = rrect(x, y, 16, 16, 496, 496, 110)
    if not bg:
        return None
    color = NAVY
    if beam(x, y):
        color = tuple(int(NAVY[i] * 0.55 + AMBER[i] * 0.45) for i in range(3))
    if rrect(x, y, 140, 382, 186, 418, 10) or rrect(x, y, 326, 382, 372, 418, 10):
        color = BODY
    if rrect(x, y, 84, 220, 428, 396, 46):
        color = BODY
        if rrect(x, y, 300, 322, 396, 340, 9):
            color = DARK
    if circle(x, y, 182, 300, 74):
        color = DARK
    if circle(x, y, 182, 300, 50):
        color = AMBER
    if circle(x, y, 166, 284, 14):
        color = (255, 236, 179)
    if circle(x, y, 360, 268, 13):
        color = AMBER
    return color + (255,)


def render(size, maskable, ss=3):
    rows = []
    scale = 512 / size
    for py in range(size):
        row = bytearray([0])
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(ss):
                for sx in range(ss):
                    c = shade((px + (sx + 0.5) / ss) * scale, (py + (sy + 0.5) / ss) * scale, maskable)
                    if c:
                        for i in range(3):
                            acc[i] += c[i] * c[3]
                        acc[3] += c[3]
            n = ss * ss
            a = acc[3] / n
            if acc[3]:
                row += bytes(int(acc[i] / acc[3]) for i in range(3)) + bytes([int(a)])
            else:
                row += b"\0\0\0\0"
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, mask in [("icon-192.png", 192, False), ("icon-512.png", 512, False), ("maskable-512.png", 512, True)]:
        (OUT / name).write_bytes(render(size, mask))
        print("Đã tạo", name)
