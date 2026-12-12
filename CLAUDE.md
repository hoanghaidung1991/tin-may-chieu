# Tin Máy Chiếu

App PWA (cài lên màn hình chính Android qua Chrome) gom **tin máy chiếu sắp ra mắt**, **giá máy chiếu đang bán** ở Việt Nam, và **tin kính thông minh** (tab thứ ba, chỉ có tin, chưa có giá). Người dùng nói tiếng Việt: trả lời, commit message và chữ trong app đều bằng tiếng Việt.

- Repo: `hoanghaidung1991/tin-may-chieu` (public), nhánh `main`.
- App chạy trên GitHub Pages: https://hoanghaidung1991.github.io/tin-may-chieu/
- Hướng dẫn cho người dùng: `HUONG-DAN.md`.

## Cấu trúc

| Tệp | Vai trò |
|---|---|
| `sources.json` | Nguồn tin (chủ yếu Google News RSS theo từ khoá + vài RSS báo), bộ lọc tiêu đề, số ngày giữ tin. |
| `sources-kinh.json` | Nguồn tin kính thông minh. |
| `scripts/fetch_news.py` | Gom tin → `site/data/feed.json`. Nguồn `"official": true` hiện nhãn "Từ hãng". Đối số `kinh` → đọc `sources-kinh.json`, ghi `site/data/glasses.json`; từ khoá/hãng/loại kính ở các biến `GLASS_*`. |
| `scripts/fetch_catalog.py` | Lấy máy đang bán + giá từ **HDradio** và **Zamaco** → `site/data/catalog.json`. Chỉ chạy lại sau ~20 giờ, trừ khi có `--force`. |
| `scripts/make_icons.py` | Tạo icon app. |
| `site/` | 3 tab: Tin máy chiếu, Máy đang bán, Kính thông minh. Trong `app.js`, hai mảng tin dùng chung giao diện qua `TOPICS` (mỗi mảng có dữ liệu, bộ lọc riêng). Giao diện: `index.html`, `app.js`, `style.css`, `sw.js` (service worker, xem offline), `manifest.webmanifest`, `icons/`. |
| `.github/workflows/update-news.yml` | Chạy mỗi 3 giờ (cron `17 */3 * * *`), khi push lên `main`, hoặc bấm tay. Gom tin, lấy giá, commit `site/data/*.json` ("Cập nhật bản tin" bởi `news-bot`), rồi đăng Pages. |

## Cập nhật nguồn tin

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
