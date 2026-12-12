# Tin Máy Chiếu – hướng dẫn

App là một trang web (PWA) cài được lên màn hình chính Android. Tin được gom tự động mỗi 3 giờ bằng GitHub Actions và đăng miễn phí trên GitHub Pages.

## Cấu trúc

| Tệp | Vai trò |
|---|---|
| `sources.json` | Danh sách nguồn tin, bộ lọc, số ngày giữ tin. **Sửa ở đây để thêm/bớt nguồn.** |
| `sources-kinh.json` | Nguồn tin cho mảng **Kính thông minh** (cách ghi giống `sources.json`). |
| `scripts/fetch_news.py` | Gom tin từ các nguồn → `site/data/feed.json`. Nguồn có `"official": true` hiện nhãn "Từ hãng". Chạy `python scripts/fetch_news.py kinh` để gom tin kính thông minh → `site/data/glasses.json`. |
| `scripts/fetch_catalog.py` | Lấy máy đang bán + giá từ HDradio và Zamaco → `site/data/catalog.json` (mỗi ngày 1 lần; `--force` để chạy ngay). |
| `site/` | Giao diện app (HTML, CSS, JS, icon, service worker). |
| `.github/workflows/update-news.yml` | Chạy gom tin mỗi 3 giờ và đăng lên GitHub Pages. |

## Đưa lên mạng (làm một lần, ~10 phút)

1. Tạo tài khoản GitHub (nếu chưa có), rồi tạo repository mới, ví dụ `tin-may-chieu`, chọn **Public**. GitHub Pages miễn phí cần repo công khai; nội dung chỉ là tin tức công khai.
2. Tải toàn bộ thư mục này lên repo (kéo thả trong trang repo → *uploading an existing file*, hoặc dùng `git push`). Nhớ tải cả thư mục ẩn `.github`.
3. Trong repo: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. Vào tab **Actions → Cập nhật bản tin → Run workflow** để chạy lần đầu.
5. Sau 1–2 phút, app có ở địa chỉ `https://<tên-tài-khoản>.github.io/tin-may-chieu/`.

## Cài lên điện thoại / máy tính bảng Android

Mở địa chỉ trên bằng **Chrome** → menu ⋮ → **Thêm vào màn hình chính / Cài đặt ứng dụng**. App mở toàn màn hình như app thường và xem được tin đã tải khi mất mạng.

## Chạy thử trên máy tính

```
python scripts/fetch_news.py
python -m http.server 8765 --directory site
```
Rồi mở http://localhost:8765

## Thêm nguồn tin

Thêm một mục vào `sources` trong `sources.json`. Có thể dùng Google News theo từ khoá bất kỳ:
`https://news.google.com/rss/search?q=<từ+khoá>+when:30d&hl=vi&gl=VN&ceid=VN:vi`
