# Bản tin (repo tin-may-chieu)

App PWA tên **"Bản tin"** (cài lên màn hình chính Android qua Chrome). Menu trái chọn mảng tin:
- **Máy chiếu**: tin tức + giá máy đang bán ở Việt Nam (thanh dưới cùng chỉ hiện ở mảng này).
- **Kính thông minh**: chỉ có tin, chưa có giá.
- **AI & AI agent**: tin từ các hãng AI trên thế giới, báo công nghệ, và GitHub (repo AI/agent mới nổi + bản phát hành của các dự án lớn).
 Người dùng nói tiếng Việt: trả lời, commit message và chữ trong app đều bằng tiếng Việt.

- Repo: `hoanghaidung1991/tin-may-chieu` (public), nhánh `main`.
- App chạy trên GitHub Pages: https://hoanghaidung1991.github.io/tin-may-chieu/
- Hướng dẫn cho người dùng: `HUONG-DAN.md`.

## Cấu trúc

| Tệp | Vai trò |
|---|---|
| `sources.json` | Nguồn tin (chủ yếu Google News RSS theo từ khoá + vài RSS báo), bộ lọc tiêu đề, số ngày giữ tin. |
| `sources-kinh.json` | Nguồn tin kính thông minh. |
| `sources-ai.json` | Nguồn tin AI. Ngoài RSS có `type: github_search` (câu tìm repo mới, ≥ `min_stars` sao), `type: github_trending` (đọc HTML trang github.com/trending theo `pages`, chỉ giữ repo khớp từ khoá AI) và `type: github_releases` (bản phát hành mới nhất). `reserve` giữ chỗ riêng ngoài `max_items`: `"github": 120` (theo chủ đề) và `"lang:vi": 150` (tin tiếng Việt chưa lọt danh sách chính; mảng kính cũng có `"lang:vi": 100`). Lý do: tin AI tiếng Anh quá nhiều, 500 tin chỉ phủ ~3 ngày nên tin Việt bị đẩy ra. Mỗi repo có id `gh-repo-<tên>` nên không trùng giữa các nguồn. |
| `scripts/fetch_news.py` | Gom tin → `site/data/feed.json`. Nguồn `"official": true` hiện nhãn "Từ hãng". Đối số `kinh` → `sources-kinh.json` → `site/data/glasses.json` (biến `GLASS_*`); đối số `ai` → `sources-ai.json` → `site/data/ai.json` (biến `AI_*`; cần `GITHUB_TOKEN` để gọi GitHub API thoải mái). |
| `scripts/fetch_catalog.py` | Lấy máy đang bán + giá từ **HDradio** và **Zamaco** → `site/data/catalog.json`. Chỉ chạy lại sau ~20 giờ, trừ khi có `--force`. |
| `scripts/make_icons.py` | Tạo icon app. |
| `site/` | Menu trái (`#drawer`) chọn view: `news`, `shop` (máy chiếu), `glasses`, `ai`. Trong `app.js`, các mảng tin dùng chung giao diện qua `TOPICS` (mỗi mảng có dữ liệu, bộ lọc riêng); chủ đề không có tin bị ẩn. Giao diện: `index.html`, `app.js`, `style.css`, `sw.js` (service worker, xem offline), `manifest.webmanifest`, `icons/`. |
| `.github/workflows/update-news.yml` | Chạy mỗi 3 giờ (cron `17 */3 * * *`), khi push lên `main`, hoặc bấm tay. Gom tin, lấy giá, commit `site/data/*.json` ("Cập nhật bản tin" bởi `news-bot`), rồi đăng Pages. |

## Cập nhật nguồn tin

- Nguồn tiếng Việt từ cửa hàng: **Sforum** (trang tin của CellphoneS, RSS theo thẻ `cellphones.com.vn/sforum/tag/<thẻ>/feed`) và **Thế Giới Di Động** (không có RSS). TGDĐ **chặn máy chủ GitHub Actions** (quá giờ chờ, làm workflow chậm thêm ~7 phút), nên lấy bài TGDĐ qua Google News `site:thegioididong.com/tin-tuc` + từ khoá. Kiểu nguồn `"type": "tgdd"` (đọc HTML) vẫn còn trong script nhưng chỉ dùng được khi chạy từ máy ở Việt Nam; đừng đưa lại vào cấu hình. `"keyword_in": "title"` = chỉ xét từ khoá trong tiêu đề.

- Thêm/bớt nguồn: sửa mảng `sources` trong `sources.json` (`name`, `lang` en/vi, `url`, `require_keyword` true/false/"brand", tuỳ chọn `official`).
- Lọc rác: `exclude_title_regex`, `min_title_words`. Thời hạn: `max_age_days` (45), `max_age_days_by_lang.vi` (120), `max_items`.
- Google News theo từ khoá: `https://news.google.com/rss/search?q=<từ+khoá>+when:30d&hl=vi&gl=VN&ceid=VN:vi`.
- Muốn lấy giá ngay sau khi sửa: commit có chữ `[catalog]` hoặc bấm Run workflow.

## Chạy thử trên máy

```
python scripts/fetch_news.py
python scripts/fetch_catalog.py --force
python -m http.server 8765 --directory site
```
`.claude/launch.json` đã có cấu hình `tin-may-chieu` (cổng 8765) cho preview.

## Quyết định đã chốt

- **Đã bỏ phần Facebook** – không gom tin từ Facebook, đừng thêm lại.
- **Danh mục máy đang bán chỉ lấy từ HDradio và Zamaco.** FPT Shop và Phong Vũ **đã bỏ** (commit `be07d7f`); đừng thêm lại nếu người dùng không yêu cầu.
- Không push lên GitHub khi người dùng chưa yêu cầu.

## Lưu ý khi làm việc

- Bot commit `site/data/*.json` mỗi 3 giờ → luôn `git pull --rebase` trước khi push để tránh xung đột.
- Không sửa tay `site/data/*.json`; chúng do script sinh ra.
- Bước lấy giá có `continue-on-error`: shop lỗi thì bản tin vẫn đăng, nên kiểm tra `updated` trong `catalog.json` nếu giá có vẻ cũ.
- Thỉnh thoảng bước deploy Pages lỗi do GitHub ("No artifacts named github-pages") – lần chạy sau tự hết, không cần sửa code.
