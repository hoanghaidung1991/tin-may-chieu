"""Gom tin máy chiếu từ các nguồn RSS trong sources.json -> site/data/feed.json.

Chỉ dùng thư viện chuẩn của Python 3.9+. Chạy: python scripts/fetch_news.py
"""
from __future__ import annotations

import email.utils
import os
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources.json"
OUT = ROOT / "site" / "data" / "feed.json"
UA = "Mozilla/5.0 (Linux; Android 14) ProjectorNews/1.0"

BRANDS = {
    "Epson": r"epson",
    "BenQ": r"benq",
    "XGIMI": r"xgimi",
    "Hisense": r"hisense",
    "Dangbei": r"dangbei",
    "Optoma": r"optoma",
    "ViewSonic": r"viewsonic",
    "Sony": r"sony",
    "JVC": r"\bjvc\b",
    "LG": r"\blg\b|cinebeam",
    "Samsung": r"samsung|freestyle",
    "Valerion": r"valerion",
    "Formovie": r"formovie|fengmi",
    "AWOL": r"\bawol\b",
    "Yaber": r"yaber",
    "Anker Nebula": r"nebula|anker",
    "Acer": r"\bacer\b",
    "Panasonic": r"panasonic",
    "Christie": r"christie",
    "Barco": r"barco",
    "NEC/Sharp": r"\bnec\b|sharp",
    "Xiaomi": r"xiaomi|redmi",
    "Wanbo": r"wanbo",
    "Beecube": r"beecube",
    "TCL": r"\btcl\b",
    "Philips": r"philips",
    "JMGO": r"jmgo",
    "Aurzen": r"aurzen",
    "Vivitek": r"vivitek",
    "Vimgo": r"vimgo",
    "Eroc": r"\beroc\b",
    "SIM2": r"\bsim2\b",
}
BRAND_RE = {k: re.compile(v, re.I) for k, v in BRANDS.items()}
# Hãng chủ yếu làm máy chiếu: nhắc tên là đủ biết tin liên quan (không gồm các tập đoàn đa ngành như Sony, LG…)
PROJECTOR_FOCUSED = ["Epson", "BenQ", "XGIMI", "Dangbei", "Optoma", "ViewSonic", "Valerion", "Formovie", "AWOL",
                     "Yaber", "Anker Nebula", "Christie", "Barco", "JMGO", "Aurzen", "Vivitek", "Vimgo", "Eroc", "SIM2"]

KEYWORD_RE = re.compile(r"projector|beamer|máy chiếu|laser tv|\bust\b|home cinema", re.I)
CATEGORY_RULES = [
    ("khuyen-mai", re.compile(r"\bdeals?\b|\bsale\b|discount|price drop|black friday|cyber monday|prime day|\d+% off|\$\d+ off|lowest price|giảm giá|khuyến mãi|ưu đãi", re.I)),
    ("tu-van", re.compile(r"\bbest\b|buying guide|top \d+|how to choose|readers' choice|\bawards?\b|nên mua|tư vấn|chọn mua|cách chọn", re.I)),
    ("danh-gia", re.compile(r"\breview\b|hands[- ]on|\btested\b|\bvs\.?\b|compared|first look|đánh giá|trải nghiệm|so sánh", re.I)),
    ("ra-mat", re.compile(r"announc|launch|unveil|debut|introduc|pre-?order|coming|teas|reveal|release|\bnew\b|\badds?\b|expands?|lineup|first|arriv|\bces\b|\bifa\b|ra mắt|công bố|trình làng|giới thiệu|sắp|mới", re.I)),
]

# Loại máy chiếu (một tin có thể thuộc nhiều loại). Thứ tự = thứ tự hiển thị trong app.
TYPES = {
    "Siêu gần (UST)": r"ultra[- ]?short[- ]?throw|\bust\b|laser tv|siêu gần|cực gần|tia cực ngắn",
    "Chiếu gần": r"(?<!ultra )(?<!ultra-)(?<!ultra)short[- ]?throw|chiếu gần|khoảng cách ngắn",
    "Chiếu xa": r"long[- ]?throw|standard[- ]?throw|chiếu xa|ống kính zoom|lens shift",
    "4K": r"\b4k\b|\buhd\b|2160p",
    "8K": r"\b8k\b",
    "Laser": r"laser|\brgb\b|tri-?laser",
    "Mini / di động": r"portable|\bmini\b|\bpico\b|pocket|battery|outdoor|camping|di động|cầm tay|bỏ túi|nhỏ gọn|\bpin\b",
    "Rạp gia đình": r"home (?:theater|theatre|cinema)|rạp (?:phim )?(?:tại|gia đình)|giải trí gia đình|phòng khách|living room",
    "Gaming": r"gaming|gamer|\bgames?\b|1[24]0 ?hz|240 ?hz|input lag|low latency|chơi game",
    "Văn phòng / giáo dục": r"business|office|classroom|education|school|meeting|conference|corporate|văn phòng|giáo dục|lớp học|trường học|hội nghị|doanh nghiệp",
    "Trình chiếu lớn": r"lumens? (?:of|and)? ?\d{2},?\d{3}|\b\d{2},?\d{3}[- ]lumen|large venue|installation|projection mapping|planetari|sân khấu|sự kiện",
}
TYPE_RE = {k: re.compile(v, re.I) for k, v in TYPES.items()}

# ---------- Chủ đề "kính thông minh" (chạy: python scripts/fetch_news.py kinh) ----------
GLASS_BRANDS = {
    "Meta": r"\bmeta\b|ray-?ban|oakley",
    "Google / Android XR": r"google|android xr|gemini",
    "Samsung": r"samsung|galaxy (?:glasses|xr)",
    "Apple": r"\bapple\b|vision pro|visionos",
    "Xreal": r"xreal|nreal",
    "Viture": r"viture",
    "Rokid": r"rokid",
    "RayNeo / TCL": r"rayneo|\btcl\b",
    "Even Realities": r"even realities|even g\d",
    "Snap": r"\bsnap\b|spectacles|snap specs",
    "Xiaomi": r"xiaomi",
    "Huawei": r"huawei",
    "Alibaba": r"alibaba|quark",
    "Amazon": r"amazon|alexa",
    "Brilliant Labs": r"brilliant labs|\bhalo\b",
    "Halliday": r"halliday",
    "Vuzix": r"vuzix",
    "Magic Leap": r"magic leap",
    "INMO": r"\binmo\b",
    "Lenovo": r"lenovo|legion glass",
    "ASUS": r"\basus\b|\brog\b",
    "HTC": r"\bhtc\b|vive eagle",
    "Solos": r"\bsolos\b",
}
# Hãng chủ yếu làm kính: nhắc tên là đủ biết tin liên quan
GLASS_FOCUSED = ["Xreal", "Viture", "Rokid", "RayNeo / TCL", "Even Realities", "Brilliant Labs", "Halliday", "Vuzix", "INMO", "Solos"]
GLASS_KEYWORD = (r"smart ?glass|\bai ?glass|\bar ?glass|\bxr ?glass|display glass|video glass|camera glass|smart eyewear|"
                 r"ray-?ban meta|meta ray-?ban|oakley meta|android xr|spectacles|"
                 r"kính thông minh|kính (?:ai|ar|xr|vr)\b|kính thực tế (?:ảo|tăng cường)|"
                 r"(?:meta|google|samsung|apple|xiaomi|alibaba|snap|amazon|huawei)\W+(?:\w+\W+){0,3}glasses")
GLASS_TYPES = {
    "Kính AI": r"\bai\b|gemini|assistant|trợ lý",
    "Có camera": r"camera",
    "Màn hình AR": r"\bar\b|augmented|\bhud\b|waveguide|in-lens display|display|tăng cường|màn hình",
    "Xem phim / chơi game": r"\bxr\b|display glasses|video glasses|virtual (?:screen|display)|movie|gaming|\bgame|xem phim|chơi game|màn hình ảo",
    "Âm thanh": r"audio|open-ear|speaker|âm thanh|\bloa\b",
    "Kính cận / thời trang": r"prescription|ray-?ban|oakley|gentle monster|warby parker|fashion|thời trang|gọng|kính cận",
    "VR / headset": r"\bvr\b|headset|vision pro|quest|thực tế ảo",
}

# ---------- Chủ đề "AI / AI agent" (chạy: python scripts/fetch_news.py ai) ----------
AI_BRANDS = {
    "OpenAI": r"openai|chatgpt|\bgpt[- ]?\d|\bsora\b|\bcodex\b",
    "Anthropic": r"anthropic|\bclaude\b",
    "Google": r"google|gemini|deepmind|\bgemma\b|nano banana|\bveo\b",
    "Meta": r"\bmeta\b|\bllama\b",
    "Microsoft": r"microsoft|copilot|azure",
    "NVIDIA": r"nvidia|nemotron",
    "Apple": r"\bapple\b|\bsiri\b",
    "Amazon": r"amazon|\baws\b|bedrock|alexa",
    "xAI": r"\bxai\b|\bgrok\b",
    "Mistral": r"mistral",
    "DeepSeek": r"deepseek",
    "Alibaba / Qwen": r"alibaba|\bqwen",
    "ByteDance": r"bytedance|doubao",
    "Baidu": r"baidu|\bernie\b",
    "Tencent": r"tencent|hunyuan",
    "Moonshot / Kimi": r"moonshot|\bkimi\b",
    "Zhipu / GLM": r"zhipu|\bglm-?\d|\bz\.ai\b",
    "MiniMax": r"minimax",
    "Hugging Face": r"hugging ?face",
    "Cohere": r"cohere",
    "Perplexity": r"perplexity",
    "Cursor": r"\bcursor\b",
    "Samsung": r"samsung",
    "GitHub": r"github",
}
AI_FOCUSED = ["OpenAI", "Anthropic", "Mistral", "DeepSeek", "Moonshot / Kimi", "Zhipu / GLM", "MiniMax", "Hugging Face", "Cohere", "Perplexity"]
AI_KEYWORD = (r"\bai\b|a\.i\.|artificial intelligence|agent|agentic|\bllms?\b|\bgpt|chatbot|chatgpt|claude|gemini|copilot|"
              r"machine learning|deep learning|neural|\bmodel|\bmcp\b|trí tuệ nhân tạo|tác tử|mô hình")
AI_TYPES = {
    "AI agent": r"agent|agentic|tác tử|trợ lý tự động",
    "Mô hình mới": r"\bmodels?\b|\bllms?\b|gpt-?\d|gemini \d|claude \w+ \d|llama \d|qwen ?\d|mô hình",
    "Mã nguồn mở": r"open[- ]source|open[- ]weights?|github|hugging ?face|mã nguồn mở",
    "Lập trình": r"\bcod(?:e|ing|er)\b|developer|\bsdk\b|\bapi\b|copilot|cursor|codex|claude code|lập trình",
    "MCP / công cụ": r"\bmcp\b|model context protocol|tool use|tools?\b|plugin|framework",
    "Hình ảnh / video": r"\bimage|video|sora|\bveo\b|nano banana|midjourney|hình ảnh",
    "Giọng nói": r"voice|speech|audio|giọng nói",
    "Robot": r"robot",
    "An toàn / chính sách": r"safety|regulat|policy|\blaws?\b|lawsuit|copyright|\bban\b|security|an toàn|luật|quy định|kiện",
    "Nghiên cứu": r"research|paper|benchmark|study|nghiên cứu",
    "Doanh nghiệp": r"enterprise|business|funding|raises|\bipo\b|valuation|revenue|acquir|doanh nghiệp|gọi vốn|doanh thu",
}

TOPIC_FILES = {  # chủ đề -> (tệp nguồn, tệp kết quả)
    "may-chieu": ("sources.json", "feed.json"),
    "kinh": ("sources-kinh.json", "glasses.json"),
    "ai": ("sources-ai.json", "ai.json"),
}


def use_topic(topic: str) -> None:
    """Đổi bộ từ khoá, hãng, loại theo chủ đề."""
    global SOURCES, OUT, BRAND_RE, PROJECTOR_FOCUSED, KEYWORD_RE, TYPE_RE
    src, out = TOPIC_FILES[topic]
    SOURCES = ROOT / src
    OUT = ROOT / "site" / "data" / out
    if topic == "kinh":
        BRAND_RE = {k: re.compile(v, re.I) for k, v in GLASS_BRANDS.items()}
        PROJECTOR_FOCUSED = GLASS_FOCUSED
        KEYWORD_RE = re.compile(GLASS_KEYWORD, re.I)
        TYPE_RE = {k: re.compile(v, re.I) for k, v in GLASS_TYPES.items()}
    elif topic == "ai":
        BRAND_RE = {k: re.compile(v, re.I) for k, v in AI_BRANDS.items()}
        PROJECTOR_FOCUSED = AI_FOCUSED
        KEYWORD_RE = re.compile(AI_KEYWORD, re.I)
        TYPE_RE = {k: re.compile(v, re.I) for k, v in AI_TYPES.items()}


# ---------- Nguồn GitHub (dùng API, không phải RSS) ----------
def github_api(path: str, params: dict | None = None):
    url = "https://api.github.com/" + path + ("?" + urllib.parse.urlencode(params) if params else "")
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:  # trên GitHub Actions có sẵn, giới hạn gọi API cao hơn
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.loads(r.read())


def repo_text(desc: str, facts: list[str]) -> tuple[str, str]:
    """Tiêu đề chỉ lấy mô tả ngắn; mô tả đầy đủ + số sao đưa xuống phần tóm tắt."""
    short = clean_text(desc, 90)
    summary = " · ".join(f for f in facts if f)
    if desc and short != desc:
        summary += " — " + desc
    return (f" – {short}" if short else ""), summary


def github_items(src: dict, now: datetime) -> list[dict]:
    """github_search: repo mới tạo đang được nhiều sao; github_releases: bản phát hành mới nhất của các repo lớn."""
    base = {"summary": "", "site": "GitHub", "lang": "en", "_require": False,
            "official": False, "fixed_category": "github"}
    out = []
    if src["type"] == "github_search":
        since = (now - timedelta(days=src.get("days", 14))).date().isoformat()
        seen = set()
        for q in src["queries"]:
            data = github_api("search/repositories", {
                "q": f"{q} created:>{since} stars:>{src.get('min_stars', 200)}",
                "sort": "stars", "order": "desc", "per_page": src.get("per_query", 15)})
            for r in data.get("items", []):
                if r["full_name"] in seen or r.get("fork") or r.get("archived"):
                    continue
                seen.add(r["full_name"])
                desc = clean_text(r.get("description") or "", 240)
                facts = [f"★ {r['stargazers_count']:,} sao".replace(",", "."), r.get("language") or "",
                         ", ".join((r.get("topics") or [])[:5])]
                tail, summary = repo_text(desc, facts)
                out.append({**base,
                            "_id": "gh-repo-" + r["full_name"].lower(),
                            "_update": True,   # số sao thay đổi -> ghi đè bản cũ
                            "title": f"Repo mới nổi: {r['full_name']}" + tail,
                            "link": r["html_url"],
                            "summary": summary,
                            "image": f"https://opengraph.githubassets.com/1/{r['full_name']}",
                            "published": r["created_at"]})
            time.sleep(2)
    elif src["type"] == "github_trending":
        # Trang github.com/trending (không có API): repo đang lên sao, kể cả repo cũ. Chỉ giữ repo về AI.
        seen = set()
        for page in src["pages"]:
            try:
                doc = fetch("https://github.com/trending" + page).decode("utf-8", "replace")
            except Exception as e:
                print(f"     trending{page}: {e}", file=sys.stderr)
                continue
            for art in re.findall(r'<article class="Box-row">(.*?)</article>', doc, re.S):
                m = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([^/"]+/[^/"]+)"', art)
                if not m or m.group(1) in seen:
                    continue
                repo = m.group(1)
                d = re.search(r'<p class="col-9[^"]*">(.*?)</p>', art, re.S)
                desc = clean_text(d.group(1) if d else "", 240)
                if not KEYWORD_RE.search(repo.replace("-", " ") + " " + desc):
                    continue
                seen.add(repo)
                lang = re.search(r'itemprop="programmingLanguage">([^<]+)<', art)
                total = re.search(r'/stargazers"[^>]*>.*?</svg>\s*([\d,]+)\s*</a>', art, re.S)
                gain = re.search(r'([\d,]+) stars? (today|this week|this month)', art)
                when = {"today": "hôm nay", "this week": "tuần này", "this month": "tháng này"}
                facts = [f"+{gain.group(1).replace(',', '.')} sao {when[gain.group(2)]}" if gain else "",
                         f"★ {total.group(1).replace(',', '.')} sao" if total else "",
                         lang.group(1).strip() if lang else ""]
                tail, summary = repo_text(desc, facts)
                out.append({**base,
                            "_id": "gh-repo-" + repo.lower(),
                            "_update": True,
                            "_keep_date": True,   # giữ ngày lần đầu lên trending
                            "title": f"Đang lên trên GitHub: {repo}" + tail,
                            "link": "https://github.com/" + repo,
                            "summary": summary,
                            "image": f"https://opengraph.githubassets.com/1/{repo}",
                            "published": now.isoformat()})
            time.sleep(1)
    elif src["type"] == "github_releases":
        for repo in src["repos"]:
            try:
                rel = github_api(f"repos/{repo}/releases/latest")
            except Exception as e:  # repo không có bản phát hành: bỏ qua
                print(f"     {repo}: {e}", file=sys.stderr)
                continue
            name = (rel.get("name") or rel.get("tag_name") or "").strip()
            body = re.sub(r"<!--.*?-->", " ", rel.get("body") or "", flags=re.S)
            body = re.sub(r"[#*`>_\[\]]|\(https?://[^)]*\)", " ", body)
            out.append({**base,
                        "_id": "gh-rel-" + repo.lower(),   # mỗi repo chỉ giữ bản mới nhất
                        "_update": True,
                        "title": f"Bản phát hành mới: {repo} {rel.get('tag_name', '')}"
                                 + (f" – {name}" if name and name != rel.get("tag_name") else ""),
                        "link": rel["html_url"],
                        "summary": clean_text(body, 240),
                        "image": f"https://opengraph.githubassets.com/1/{repo}",
                        "published": rel.get("published_at") or now.isoformat()})
            time.sleep(0.5)
    return out

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "media": "http://search.yahoo.com/mrss/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}


RETRY_CODES = {429, 500, 502, 503, 504}   # lỗi tạm thời: chờ rồi thử lại
RETRY_WAITS = (10, 30)                     # giây chờ trước lần thử lại thứ 1, thứ 2
BLOCKED_HOSTS: set[str] = set()            # trang đã từ chối liên tục trong lần chạy này -> bỏ qua luôn


class HostBlocked(Exception):
    pass


def fetch(url: str) -> bytes:
    """Tải một địa chỉ. Gặp lỗi tạm thời (429/5xx, quá giờ) thì chờ rồi thử lại tối đa 2 lần.
    Nếu vẫn lỗi, đánh dấu cả trang (vd. news.google.com) là đang chặn để các nguồn sau cùng trang
    bỏ qua ngay, không phải chờ thêm."""
    host = urllib.parse.urlsplit(url).netloc
    if host in BLOCKED_HOSTS:
        raise HostBlocked(f"{host} đang từ chối, bỏ qua lần này")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in RETRY_CODES:
                raise
            err, retry_after = e, e.headers.get("Retry-After", "")
        except (urllib.error.URLError, TimeoutError) as e:
            err, retry_after = e, ""
        if attempt == len(RETRY_WAITS):
            break
        wait = RETRY_WAITS[attempt]
        if retry_after.isdigit():
            wait = min(max(wait, int(retry_after)), 60)
        print(f"     {host}: {err} – thử lại sau {wait} giây", file=sys.stderr)
        time.sleep(wait)
    BLOCKED_HOSTS.add(host)
    raise err


def clean_text(s: str | None, limit: int = 300) -> str:
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= limit else s[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def find_image(el: ET.Element, raw_desc: str) -> str:
    for tag in ("media:content", "media:thumbnail"):
        for m in el.findall(tag, NS):
            url = m.get("url", "")
            if url and (m.get("medium") in (None, "image") or re.search(r"\.(jpe?g|png|webp)", url, re.I)):
                return url
    enc = el.find("enclosure")
    if enc is not None and (enc.get("type", "").startswith("image") or re.search(r"\.(jpe?g|png|webp)", enc.get("url", ""), re.I)):
        return enc.get("url", "")
    m = re.search(r'<img[^>]+src="([^"]+)"', raw_desc or "")
    return html.unescape(m.group(1)) if m else ""


def parse_tgdd(data: bytes, src: dict, now: datetime) -> list[dict]:
    """Trang tin Thế Giới Di Động (không có RSS): mỗi bài là <a href="/tin-tuc/...-<số>"> có <h3> tiêu đề,
    <figure> mô tả, ảnh ở data-original, ngày dạng "dd/mm" hoặc "N giờ/ngày trước"."""
    doc = data.decode("utf-8", "replace")
    out, seen = [], set()
    for m in re.finditer(r'<a[^>]+href="((?:https://www\.thegioididong\.com)?/tin-tuc/[a-z0-9-]+-\d{6,})"[^>]*>(.*?)</a>', doc, re.S):
        path, block = m.group(1), m.group(2)
        link = path if path.startswith("http") else "https://www.thegioididong.com" + path
        h = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.S)
        if not h or link in seen:   # liên kết không có tiêu đề (menu, quảng cáo) -> bỏ
            continue
        seen.add(link)
        fig = re.search(r"<figure[^>]*>(.*?)</figure>", block, re.S)
        img = re.search(r'data-original="([^"]+)"', block) or re.search(r'<img[^>]+src="(https?://[^"]+)"', block)
        date = now
        dm = re.search(r">\s*(\d{1,2})/(\d{1,2})\s*<", block)
        rel = re.search(r"(\d+)\s*(phút|giờ|ngày|tuần)\s*trước", clean_text(block, 2000))
        if dm:
            day, mon = int(dm.group(1)), int(dm.group(2))
            try:
                date = now.replace(month=mon, day=day, hour=0, minute=0, second=0, microsecond=0)
                if date > now:   # "dd/mm" của năm trước
                    date = date.replace(year=now.year - 1)
            except ValueError:
                date = now
        elif rel:
            n, unit = int(rel.group(1)), rel.group(2)
            date = now - timedelta(**{{"phút": "minutes", "giờ": "hours", "ngày": "days", "tuần": "weeks"}[unit]: n})
        out.append({
            "title": clean_text(h.group(1), 220),
            "link": link,
            "summary": clean_text(fig.group(1)) if fig else "",
            "image": html.unescape(img.group(1)) if img else "",
            "site": "Thế Giới Di Động",
            "published": date.isoformat(),
            "lang": "vi",
            "_require": src.get("require_keyword", True),
            "official": False,
        })
    return out


def parse_feed(data: bytes, src: dict) -> list[dict]:
    root = ET.fromstring(data)
    items = root.findall(".//item") or root.findall(".//atom:entry", NS)
    out = []
    for el in items:
        title = el.findtext("title") or el.findtext("atom:title", namespaces=NS) or ""
        link = el.findtext("link") or ""
        if not link:
            a = el.find("atom:link", NS)
            link = a.get("href", "") if a is not None else ""
        raw_desc = el.findtext("description") or el.findtext("atom:summary", namespaces=NS) or el.findtext("content:encoded", namespaces=NS) or ""
        date = parse_date(el.findtext("pubDate") or el.findtext("atom:updated", namespaces=NS) or el.findtext("atom:published", namespaces=NS))
        source_el = el.find("source")
        site = (source_el.text or "").strip() if source_el is not None else ""
        title = clean_text(title, 220)
        if site and title.endswith(" - " + site):
            title = title[: -len(site) - 3].strip()
        desc = clean_text(raw_desc)
        # Google News chỉ lặp lại tiêu đề trong mô tả -> bỏ
        if "news.google.com" in src["url"] or desc.startswith(title[:40]):
            desc = ""
        out.append({
            "title": title,
            "link": link.strip(),
            "summary": desc,
            "image": find_image(el, raw_desc),
            "site": site or src["name"].split(" – ")[0],
            "published": date.isoformat() if date else None,
            "lang": src.get("lang", "en"),
            "_require": src.get("require_keyword", True),
            "official": bool(src.get("official")),
        })
    return out


def classify(item: dict) -> None:
    text = f"{item['title']} {item['summary']}"
    item["brands"] = [b for b, r in BRAND_RE.items() if r.search(text)]
    item["types"] = [t for t, r in TYPE_RE.items() if r.search(text)]
    item["category"] = item.get("fixed_category") or next((c for c, r in CATEGORY_RULES if r.search(item["title"])), "tin-khac")


def norm_key(title: str) -> str:
    t = re.sub(r"[^\w]+", " ", title.lower()).strip()
    return hashlib.sha1(t[:90].encode()).hexdigest()[:16]


def main() -> int:
    topic = sys.argv[1] if len(sys.argv) > 1 else "may-chieu"
    if topic not in TOPIC_FILES:
        print(f"Chủ đề không có: {topic}. Dùng: {', '.join(TOPIC_FILES)}", file=sys.stderr)
        return 2
    use_topic(topic)
    cfg = json.loads(SOURCES.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=cfg.get("max_age_days", 45))
    exclude = re.compile(cfg.get("exclude_title_regex") or r"(?!x)x", re.I)
    min_words = cfg.get("min_title_words", 0)
    lang_cutoff = {k: now - timedelta(days=v) for k, v in cfg.get("max_age_days_by_lang", {}).items()}

    merged: dict[str, dict] = {}
    if OUT.exists():
        try:
            for it in json.loads(OUT.read_text(encoding="utf-8")).get("items", []):
                merged[it["id"]] = it
        except (ValueError, KeyError):
            pass

    status = []
    for n, src in enumerate(cfg["sources"]):
        if n:
            time.sleep(2)  # tránh bị Google News chặn (HTTP 429)
        try:
            if src.get("type", "rss").startswith("github"):
                items = github_items(src, now)
            elif src.get("type") == "tgdd":
                items = parse_tgdd(fetch(src["url"]), src, now)
            else:
                items = parse_feed(fetch(src["url"]), src)
            kept = 0
            for it in items:
                need = it.pop("_require")
                if not it["title"] or not it["link"]:
                    continue
                if exclude.search(it["title"]) or len(it["title"].split()) < min_words:
                    continue
                # "keyword_in": "title" = chỉ xét tiêu đề (trang tin tổng hợp hay nhắc "AI" trong mô tả quảng cáo)
                text = it["title"] if src.get("keyword_in") == "title" else it["title"] + " " + it["summary"]
                # require_keyword: true = phải có từ khoá của chủ đề (máy chiếu / kính / AI);
                # "brand" = có từ khoá HOẶC tên một hãng chuyên của chủ đề
                if need == "brand":
                    if not (KEYWORD_RE.search(text) or any(BRAND_RE[b].search(text) for b in PROJECTOR_FOCUSED)):
                        continue
                elif need and not KEYWORD_RE.search(text):
                    continue
                classify(it)
                it["id"] = it.pop("_id", None) or norm_key(it["title"])
                update = it.pop("_update", False)
                if not update:
                    it.pop("_keep_date", None)
                it.setdefault("published", None)
                it["published"] = it["published"] or now.isoformat()
                old = merged.get(it["id"])
                if old and update:  # tin GitHub: thay bằng số liệu mới (số sao, bản phát hành mới)
                    if it.pop("_keep_date", False):
                        it["published"] = old["published"]
                    merged[it["id"]] = it
                    continue
                if old:
                    if not old.get("image") and it["image"]:
                        old["image"] = it["image"]
                    if it["official"]:
                        old["official"] = True
                    continue
                it.pop("_keep_date", None)
                merged[it["id"]] = it
                kept += 1
            status.append({"name": src["name"], "ok": True, "new": kept})
            print(f"OK   {src['name']}: {len(items)} bài, {kept} mới")
        except Exception as e:  # một nguồn lỗi không làm hỏng cả bản tin
            status.append({"name": src["name"], "ok": False, "error": str(e)[:120]})
            print(f"LỖI {src['name']}: {e}", file=sys.stderr)

    items = [i for i in merged.values()
             if datetime.fromisoformat(i["published"]) >= lang_cutoff.get(i.get("lang"), cutoff)
             and not exclude.search(i["title"]) and len(i["title"].split()) >= min_words]
    for i in items:
        classify(i)
    items.sort(key=lambda i: i["published"], reverse=True)
    # "reserve": chỗ riêng, ngoài giới hạn max_items, để một loại tin không bị tin khác đẩy ra:
    #   "github": 120   -> giữ thêm tối đa 120 tin thuộc chủ đề GitHub (tin GitHub không tính vào max_items)
    #   "lang:vi": 150  -> giữ thêm tối đa 150 tin tiếng Việt chưa lọt vào danh sách chính
    reserve = cfg.get("reserve", {})
    cats = {k for k in reserve if not k.startswith("lang:")}
    kept_items = [i for i in items if i.get("category") not in cats][: cfg.get("max_items", 400)]
    chosen = {i["id"] for i in kept_items}
    for key, n in reserve.items():
        if key.startswith("lang:"):
            lang = key[5:]
            extra = [i for i in items if i.get("lang") == lang and i.get("category") not in cats and i["id"] not in chosen][:n]
        else:
            extra = [i for i in items if i.get("category") == key][:n]
        kept_items += extra
        chosen.update(i["id"] for i in extra)
    items = sorted(kept_items, key=lambda i: i["published"], reverse=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": now.isoformat(), "sources": status, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {len(items)} bài vào {OUT.relative_to(ROOT)}")
    return 0 if any(s["ok"] for s in status) else 1


if __name__ == "__main__":
    sys.exit(main())
