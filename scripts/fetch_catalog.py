"""Lấy danh sách máy chiếu đang bán (giá, ảnh, thông số) từ cửa hàng Việt Nam -> site/data/catalog.json.

Nguồn: FPT Shop, Phong Vũ, HDradio (chỉ đọc trang danh mục công khai, robots.txt cho phép).
Mặc định chỉ chạy lại khi dữ liệu cũ hơn 20 giờ, để không gọi shop quá dày. Thêm --force để chạy ngay.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_news import BRAND_RE, TYPE_RE  # dùng chung cách nhận diện hãng / loại máy

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "catalog.json"
UA = "Mozilla/5.0 (Linux; Android 14) TinMayChieuBot/1.0"
DELAY = 2.5  # giây nghỉ giữa hai lần gọi cùng một shop
MIN_AGE = timedelta(hours=20)

HDRADIO_PAGES = [
    "may-chieu", "may-chieu-sieu-gan", "may-chieu-mini", "may-chieu-phim-4k", "may-chieu-8k", "may-chieu-3d",
    "may-chieu-xgimi", "may-chieu-jmgo", "may-chieu-epson", "may-chieu-benq", "may-chieu-sony", "may-chieu-jvc",
    "may-chieu-lg", "may-chieu-samsung", "may-chieu-optoma", "may-chieu-viewsonic", "may-chieu-formovie",
    "may-chieu-yaber", "may-chieu-vivitek", "may-chieu-christie", "may-chieu-barco", "may-chieu-sim2",
]


def get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "vi-VN,vi;q=0.9"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def ld_json(page: str) -> list:
    out = []
    for m in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try:
            d = json.loads(m)
        except ValueError:
            continue
        out.extend(d if isinstance(d, list) else [d])
    return out


# ---------------- Từng cửa hàng ----------------

def shop_fpt() -> list[dict]:
    page = get("https://fptshop.com.vn/may-chieu")
    items = []
    for d in ld_json(page):
        if d.get("@type") != "CollectionPage":
            continue
        for li in d.get("mainEntity", {}).get("itemListElement", []):
            p = li.get("item", {})
            offer = p.get("offers") or {}
            if not p.get("name") or not offer.get("price"):
                continue
            items.append({
                "shop": "FPT Shop",
                "name": p["name"],
                "url": p.get("url") or offer.get("url"),
                "image": p.get("image") if isinstance(p.get("image"), str) else (p.get("image") or [""])[0],
                "brand": (p.get("brand") or {}).get("name", ""),
                "price": int(float(offer["price"])),
                "old_price": None,
                "in_stock": "InStock" in str(offer.get("availability", "InStock")),
            })
    return items


def shop_phongvu() -> list[dict]:
    items, page_no, pages = [], 1, 1
    while page_no <= pages and page_no <= 5:
        page = get(f"https://phongvu.vn/c/may-chieu?p={page_no}")
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
        if not m:
            break
        pp = json.loads(m.group(1))["props"]["pageProps"]
        pages = (pp.get("serverPagination") or {}).get("totalPages", 1)
        for p in pp.get("serverProducts", []):
            price = (p.get("price") or {})
            latest = price.get("latestPrice")
            if not latest:
                continue
            path = ((p.get("link") or {}).get("as") or {}).get("pathname", "")
            retail = price.get("supplierRetailPrice")
            items.append({
                "shop": "Phong Vũ",
                "name": p["name"],
                "url": "https://phongvu.vn" + path if path else "https://phongvu.vn/c/may-chieu",
                "image": p.get("imageUrl", ""),
                "brand": (p.get("brand") or {}).get("name", ""),
                "price": int(latest),
                "old_price": int(retail) if retail and retail > latest else None,
                "in_stock": (p.get("stockQuantity") or 0) > 0 or bool(p.get("isPreOrder")),
            })
        page_no += 1
        time.sleep(DELAY)
    return items


def _vnd(s: str | None) -> int | None:
    if not s:
        return None
    digits = re.sub(r"\D", "", s)
    return int(digits) if digits else None


def shop_hdradio() -> list[dict]:
    found: dict[str, dict] = {}
    for n, slug in enumerate(HDRADIO_PAGES):
        if n:
            time.sleep(DELAY)
        try:
            page = get(f"https://hdradio.vn/{slug}/")
        except Exception as e:  # một trang lỗi thì bỏ qua trang đó
            print(f"  HDradio /{slug}/: {e}", file=sys.stderr)
            continue
        images = {}
        for d in ld_json(page):
            if d.get("@type") == "ItemList":
                for li in d.get("itemListElement", []):
                    if li.get("url"):
                        images[li["url"].replace("https://hdradio.vn", "")] = li.get("image", "")
        cards = re.finditer(
            r'class="stretched-link" href="(?P<href>/[^"]+\.html)">(?P<name>[^<]+)</a></div>'
            r'<div class="width-70p">(?P<prices>.*?)</div>', page, re.S)
        for c in cards:
            href = c.group("href")
            if href in found:
                continue
            prices = c.group("prices")
            new = re.search(r'price-new"><b>([\d.]+)', prices)
            old = re.search(r'price-old"><b>([\d.]+)', prices)
            price = _vnd(new.group(1) if new else None)
            if not price:  # "Liên hệ" -> không có giá
                continue
            found[href] = {
                "shop": "HDradio",
                "name": html.unescape(c.group("name")).strip(),
                "url": "https://hdradio.vn" + href,
                "image": images.get(href, ""),
                "brand": "",
                "price": price,
                "old_price": _vnd(old.group(1) if old else None),
                "in_stock": True,
            }
    return list(found.values())


# Danh mục của Zamaco -> phân khúc / loại máy (do chính shop phân loại, chính xác hơn đoán từ tên)
ZAMACO_HOME = {"may-chieu-gia-dinh", "may-chieu-home-cinema", "may-chieu-phong-ngu", "may-chieu-gaming", "may-chieu-mini"}
ZAMACO_TYPES = {
    "may-chieu-sieu-gan": "Siêu gần (UST)", "may-chieu-gan": "Chiếu gần", "may-chieu-mini": "Mini / di động",
    "may-chieu-gaming": "Gaming", "may-chieu-4k": "4K", "may-chieu-8k": "8K", "may-chieu-laser": "Laser",
    "may-chieu-home-cinema": "Rạp gia đình", "may-chieu-van-phong": "Văn phòng / giáo dục",
    "may-chieu-hoi-truong": "Trình chiếu lớn",
}


def shop_zamaco() -> list[dict]:
    """Zamaco (WooCommerce): dùng API sản phẩm công khai của cửa hàng, danh mục 'Máy chiếu'."""
    items, page, pages = [], 1, 1
    fields = "name,permalink,prices,images,categories,brands,attributes,is_in_stock,short_description"
    while page <= pages and page <= 10:
        req = urllib.request.Request(
            f"https://zamaco.vn/wp-json/wc/store/v1/products?category=126&per_page=100&page={page}&_fields={fields}",
            headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            pages = int(r.headers.get("X-WP-TotalPages") or 1)
            data = json.loads(r.read().decode("utf-8"))
        for p in data:
            cats = {c["slug"] for c in p.get("categories", [])}
            attrs = {a["name"]: ", ".join(t["name"] for t in a.get("terms", [])) for a in p.get("attributes", [])}
            pr = p.get("prices") or {}
            price = int(pr.get("price") or 0) or None          # 0 = "Liên hệ"
            regular = int(pr.get("regular_price") or 0) or None
            imgs = p.get("images") or []
            if cats & ZAMACO_HOME:
                seg = "Gia đình / giải trí"
            elif "may-chieu-hoi-truong" in cats:
                seg = "Chuyên nghiệp / sự kiện"
            elif "may-chieu-van-phong" in cats:
                seg = "Văn phòng / giáo dục"
            else:
                seg = None
            items.append({
                "shop": "Zamaco",
                "name": html.unescape(p["name"]),
                "url": p["permalink"],
                "image": (imgs[0].get("thumbnail") or imgs[0].get("src", "")) if imgs else "",
                "brand": (p.get("brands") or [{}])[0].get("name", ""),
                "price": price,
                "old_price": regular if price and regular and regular > price else None,
                "in_stock": bool(p.get("is_in_stock", True)),
                # gợi ý thông số cho phần phân tích bên dưới
                "hint": " ".join(filter(None, [attrs.get("Độ phân giải", ""), attrs.get("Nguồn sáng", "")])),
                "lumen_text": re.sub(r"<[^>]+>", " ", html.unescape(p.get("short_description", ""))),
                "seg_hint": seg,
                "type_hints": [t for c, t in ZAMACO_TYPES.items() if c in cats],
            })
        page += 1
        time.sleep(DELAY)
    return items


SHOPS = {"FPT Shop": shop_fpt, "Phong Vũ": shop_phongvu, "HDradio": shop_hdradio, "Zamaco": shop_zamaco}
STALE_DROP = timedelta(days=7)  # giá cũ hơn mức này (shop chặn/lỗi lâu ngày) thì bỏ, tránh hiện giá sai

# ---------------- Đọc thông số từ tên sản phẩm ----------------

def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").lower()


RESOLUTIONS = [  # (nhãn, mẫu) theo thứ tự ưu tiên
    ("8K", r"\b8k\b"),
    ("4K", r"\b4k\b|\buhd\b|3840\s*[x×]\s*2160|2160p"),
    ("WUXGA", r"wuxga|1920\s*[x×]\s*1200"),
    ("Full HD", r"full\s*hd|\bfhd\b|1080p?|1920\s*[x×]\s*1080"),
    ("WXGA", r"wxga|1280\s*[x×]\s*800"),
    ("XGA", r"\bxga\b|1024\s*[x×]\s*768"),
    ("HD", r"\bhd\b|720p"),
]
RES_RE = [(k, re.compile(v, re.I)) for k, v in RESOLUTIONS]
LUMEN_RE = re.compile(r"(\d{1,2}[.,]?\d{3}|\d{3,5})\s*(ansi|iso|cvia|ansi\s*/\s*iso)?\s*(?:lumens?|lm|al)\b", re.I)
ACCESSORY_RE = re.compile(r"màn chiếu|man chieu|giá treo|gia treo|khung treo|bóng đèn|bong den|remote|điều khiển|"
                          r"túi đựng|tui dung|chân đế|chan de|cáp|screen|\bcombo\b|loa\b", re.I)
DESCRIPTORS = re.compile(
    r"\b(máy chiếu|may chieu|thông minh|văn phòng|siêu gần|cực gần|gần|xa|chuyên dụng|chuyên nghiệp|mini|"
    r"cầm tay|di động|gia đình|giải trí|xem phim|phim|chính hãng|laser|led|4k|8k|full hd|fhd|hd|uhd|"
    r"projector|chiếu|giá rẻ|new|mới|bản quốc tế|quốc tế|phiên bản|version)\b", re.I)


def model_key(name: str, brand: str) -> str:
    """Khóa gom cùng một model ở nhiều shop: hãng + phần tên trước dấu phẩy / ngoặc."""
    base = re.split(r"[,(|/–]| - ", name, maxsplit=1)[0]
    base = DESCRIPTORS.sub(" ", base)
    base = fold(base)
    if brand:
        base = base.replace(fold(brand), " ")
    toks = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", base)
    return fold(brand or "?") + ":" + " ".join(toks)


def detect_brand(name: str, given: str) -> str:
    for b, r in BRAND_RE.items():
        if r.search(name):
            return b
    if given:
        g = given.strip()
        return g if g.upper() != g or len(g) <= 4 else g.title()
    m = re.match(r"(?:máy chiếu\s+)?(?:[a-zà-ỹ ]+?\s)?([A-Z][A-Za-z0-9]+)", name, re.I)
    return m.group(1) if m else "Khác"


def segment(text: str, res: str, lumens: int | None) -> str:
    t = fold(text)
    if re.search(r"chuyen dung|hoi truong|san khau|su kien|installation|christie|barco|ip5x|\bpt-(?:r|m|f)z|eb-pu|eb-l\d{4}", t) \
            or (lumens and lumens >= 7000 and re.search(
                r"ansi|iso|epson|sony|\blg\b|optoma|viewsonic|panasonic|benq|vivitek|\bnec\b|christie|barco", t)):
        return "Chuyên nghiệp / sự kiện"
    if re.search(r"van phong|giao duc|hoc tap|truong hoc|lop hoc|business|\beb-[ewxl]|pt-l|\bmx\d|\bmw\d|\bms\d|\bpa\d|\bps\d", t) \
            or res in ("XGA", "WXGA"):
        return "Văn phòng / giáo dục"
    return "Gia đình / giải trí"


def specs(name: str) -> dict:
    res = next((k for k, r in RES_RE if r.search(name)), "")
    lum, unit = None, ""
    m = LUMEN_RE.search(name)
    if m:
        lum = int(re.sub(r"\D", "", m.group(1)))
        unit = (m.group(2) or "").upper().replace(" ", "") or ("ANSI" if m.group(0).lower().endswith("al") else "")
    types = [t for t, r in TYPE_RE.items() if r.search(name)]
    if re.search(r"siêu gần|cực gần|\bust\b|ultra short", name, re.I) and "Siêu gần (UST)" not in types:
        types.insert(0, "Siêu gần (UST)")
    if re.search(r"(?<!siêu )(?<!cực )\bgần\b|short throw|-st\b", name, re.I) and not types[:1] == ["Siêu gần (UST)"] \
            and "Chiếu gần" not in types:
        types.insert(0, "Chiếu gần")
    if res in ("4K", "8K") and res not in types:
        types.append(res)
    return {"resolution": res, "lumens": lum, "lumen_unit": unit, "types": types}


def main() -> int:
    force = "--force" in sys.argv
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except ValueError:
            old = {}
    now = datetime.now(timezone.utc)
    if not force and old.get("updated") and now - datetime.fromisoformat(old["updated"]) < MIN_AGE:
        print("Danh mục còn mới (<20 giờ), bỏ qua. Dùng --force để chạy lại.")
        return 0

    offers, status = [], []
    old_offers = {}
    old_time = old.get("updated") or now.isoformat()
    for p in old.get("products", []):
        for o in p.get("offers", []):
            old_offers.setdefault(o["shop"], []).append({
                **o, "name": o.get("name") or p["name"], "image": p.get("image", ""),
                "checked": o.get("checked") or old_time,
                "seg_hint": p.get("seg_hint"), "type_hints": p.get("types", []) if p.get("seg_hint") else [],
            })
    old_status = {s["name"]: s for s in old.get("shops", [])}

    for n, (shop, fn) in enumerate(SHOPS.items()):
        try:
            got = fn()
            if not got:
                raise RuntimeError("không đọc được sản phẩm nào (có thể shop đổi giao diện)")
            for o in got:
                o["checked"] = now.isoformat()
            offers.extend(got)
            status.append({"name": shop, "ok": True, "count": len(got), "checked": now.isoformat()})
            print(f"OK   {shop}: {len(got)} sản phẩm")
        except Exception as e:
            # giữ dữ liệu cũ của shop này (tối đa 7 ngày) để app không bị trống
            kept = [o for o in old_offers.get(shop, [])
                    if now - datetime.fromisoformat(o["checked"]) <= STALE_DROP]
            offers.extend(kept)
            last_ok = (old_status.get(shop) or {}).get("checked") or (min(o["checked"] for o in kept) if kept else None)
            status.append({"name": shop, "ok": False, "error": str(e)[:150], "count": len(kept), "checked": last_ok})
            print(f"LỖI {shop}: {e} (giữ {len(kept)} sản phẩm cũ)", file=sys.stderr)

    products: dict[str, dict] = {}
    for o in offers:
        name = re.sub(r"\s+", " ", o["name"]).strip()
        if ACCESSORY_RE.search(name) and not re.search(r"máy chiếu|projector", name, re.I):
            continue
        if re.match(r"(combo|kệ|chân|giá treo|giá đỡ|khung|màn|túi|ốp|remote|điều khiển|bóng đèn|cáp)\b", name, re.I):
            continue
        brand = detect_brand(name, o.get("brand", ""))
        key = model_key(name, brand)
        sp = specs((name + " " + o.get("hint", "")).strip())
        if not sp["lumens"] and o.get("lumen_text"):
            ls = specs(o["lumen_text"])
            sp["lumens"], sp["lumen_unit"] = ls["lumens"], ls["lumen_unit"]
        sp["types"] = list(dict.fromkeys(sp["types"] + (o.get("type_hints") or [])))
        p = products.get(key)
        if not p:
            p = products[key] = {"key": key, "name": name, "brand": brand, "image": o.get("image", ""), "offers": [], **sp}
        else:
            # bổ sung thông số còn thiếu từ shop khác
            if not p["resolution"]:
                p["resolution"] = sp["resolution"]
            if not p["lumens"] and sp["lumens"]:
                p["lumens"], p["lumen_unit"] = sp["lumens"], sp["lumen_unit"]
            p["types"] = list(dict.fromkeys(p["types"] + sp["types"]))
            if len(name) > len(p.get("name_long", p["name"])):
                p["name_long"] = name   # tên dài hơn thường chứa nhiều thông số hơn
            p["image"] = p["image"] or o.get("image", "")
        if o.get("seg_hint"):
            p["seg_hint"] = o["seg_hint"]
        if any(x["shop"] == o["shop"] and x["url"] == o["url"] for x in p["offers"]):
            continue
        p["offers"].append({k: o[k] for k in ("shop", "url", "price", "old_price", "in_stock", "checked")} | {"name": name})

    out = []
    for p in products.values():
        # còn hàng & có giá trước, rẻ trước; "Liên hệ" (không giá) xuống cuối
        p["offers"].sort(key=lambda x: (not x["in_stock"], x["price"] is None, x["price"] or 0))
        priced = [x for x in p["offers"] if x["price"]]
        p["min_price"] = priced[0]["price"] if priced else None
        p["in_stock"] = p["offers"][0]["in_stock"]
        full = p.get("name_long", p["name"])
        p["segment"] = p.get("seg_hint") or segment(full, p["resolution"], p["lumens"])
        out.append(p)
    out.sort(key=lambda p: (p["brand"], p["min_price"] or 10**12))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": now.isoformat(), "shops": status, "products": out},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {len(out)} model ({len(offers)} tin bán) vào {OUT.relative_to(ROOT)}")
    return 0 if any(s["ok"] for s in status) else 1


if __name__ == "__main__":
    sys.exit(main())
