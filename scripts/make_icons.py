"""Vẽ icon app (PNG) bằng Python thuần, không cần thư viện ngoài. Chạy: python scripts/make_icons.py"""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "site" / "icons"

NAVY = (15, 23, 42)
BODY = (241, 245, 249)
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


def star(x, y, cx, cy, r):
    """Ngôi sao 4 cánh (hình astroid) – biểu tượng tin mới / AI."""
    dx, dy = abs(x - cx), abs(y - cy)
    return dx ** 0.5 + dy ** 0.5 <= r ** 0.5


SHEET = (100, 116, 139)   # tờ báo phía sau
LINE = (148, 163, 184)    # dòng chữ


def shade(x, y, maskable):
    """Màu (r,g,b,a) tại toạ độ trên lưới 512, hoặc None nếu trong suốt.
    Hình: hai tờ báo chồng nhau, góc trên có huy hiệu ngôi sao (tin mới, AI)."""
    if maskable:
        bg = True
        x, y = 256 + (x - 256) / 0.78, 256 + (y - 256) / 0.78  # thu nhỏ vào vùng an toàn
    else:
        bg = rrect(x, y, 16, 16, 496, 496, 110)
    if not bg:
        return None
    color = NAVY
    if rrect(x, y, 146, 100, 430, 372, 30):          # tờ phía sau
        color = SHEET
    if rrect(x, y, 82, 140, 366, 420, 30):           # tờ phía trước
        color = BODY
        if rrect(x, y, 114, 172, 334, 214, 10):      # tít lớn
            color = AMBER
        elif rrect(x, y, 114, 238, 206, 316, 12):    # ảnh
            color = DARK
        elif any(rrect(x, y, 224, y0, 334, y0 + 14, 7) for y0 in (240, 270, 300)):
            color = LINE
        elif any(rrect(x, y, 114, y0, x1, y0 + 14, 7) for y0, x1 in ((340, 334), (370, 290))):
            color = LINE
    if circle(x, y, 372, 140, 74):                   # viền huy hiệu
        color = NAVY
    if circle(x, y, 372, 140, 60):                   # huy hiệu
        color = AMBER
        if star(x, y, 372, 140, 40):
            color = NAVY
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
    import sys
    sys.stdout.reconfigure(encoding="utf-8")  # in được chữ Việt trên Windows
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, mask in [("icon-192.png", 192, False), ("icon-512.png", 512, False), ("maskable-512.png", 512, True)]:
        (OUT / name).write_bytes(render(size, mask))
        print("Đã tạo", name)
