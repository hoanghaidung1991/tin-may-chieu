'use strict';

const CATS = [
  { id: '', label: 'Tất cả' },
  { id: 'ra-mat', label: 'Sắp ra mắt & mới', short: 'Ra mắt' },
  { id: 'official', label: 'Từ hãng' },
  { id: 'danh-gia', label: 'Đánh giá', short: 'Đánh giá' },
  { id: 'tu-van', label: 'Tư vấn mua', short: 'Tư vấn' },
  { id: 'khuyen-mai', label: 'Khuyến mãi', short: 'Khuyến mãi' },
  { id: 'github', label: 'GitHub', short: 'GitHub' },
  { id: 'tin-khac', label: 'Khác', short: 'Tin khác' },
  { id: 'saved', label: 'Đã lưu' },
];
const CAT_BY_ID = Object.fromEntries(CATS.map(c => [c.id, c]));
// Cùng thứ tự với TYPES trong scripts/fetch_news.py
const TYPES = ['Siêu gần (UST)', 'Chiếu gần', 'Chiếu xa', '4K', '8K', 'Laser', 'Mini / di động',
  'Rạp gia đình', 'Gaming', 'Văn phòng / giáo dục', 'Trình chiếu lớn'];
// Cùng thứ tự với GLASS_TYPES trong scripts/fetch_news.py
const GLASS_TYPES = ['Kính AI', 'Có camera', 'Màn hình AR', 'Xem phim / chơi game', 'Âm thanh', 'Kính cận / thời trang', 'VR / headset'];
// Cùng thứ tự với AI_TYPES trong scripts/fetch_news.py
const AI_TYPES = ['AI agent', 'Mô hình mới', 'Mã nguồn mở', 'Lập trình', 'MCP / công cụ', 'Hình ảnh / video', 'Giọng nói',
  'Robot', 'An toàn / chính sách', 'Nghiên cứu', 'Doanh nghiệp'];
// Các mảng tin dùng chung giao diện bản tin: máy chiếu (news), kính thông minh (glasses), AI (ai)
const TOPICS = {
  news: { file: 'data/feed.json', types: TYPES, filterKey: 'filter', typeAll: 'Mọi loại máy', fallback: 'Máy chiếu',
    search: 'Tìm model, hãng, tính năng…', reload: 'Tải lại bản tin' },
  glasses: { file: 'data/glasses.json', types: GLASS_TYPES, filterKey: 'glassFilter', typeAll: 'Mọi loại kính', fallback: 'Kính thông minh',
    search: 'Tìm kính: hãng, model, tính năng…', reload: 'Tải lại tin kính thông minh' },
  ai: { file: 'data/ai.json', types: AI_TYPES, filterKey: 'aiFilter', typeAll: 'Mọi chủ đề', fallback: 'AI',
    search: 'Tìm: hãng, mô hình, agent, repo…', reload: 'Tải lại tin AI' },
};
// Tên mảng hiện cạnh tên app; "Máy đang bán" thuộc mảng máy chiếu
const SECTION_NAME = { news: 'Máy chiếu', shop: 'Máy chiếu', glasses: 'Kính thông minh', ai: 'AI' };
const SEGMENTS = ['Gia đình / giải trí', 'Văn phòng / giáo dục', 'Chuyên nghiệp / sự kiện'];
const PAGE = 30;
const STALE_MS = 30 * 60 * 1000;
const STALE_PRICE_MS = 2 * 24 * 3600 * 1000;   // giá cũ hơn 2 ngày thì ghi rõ ngày

const $ = s => document.querySelector(s);
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('pn.' + k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem('pn.' + k, JSON.stringify(v)); },
};

const state = {
  view: store.get('view', 'news'),
  q: '',
  // Bản tin: mỗi mảng (máy chiếu, kính thông minh) có dữ liệu và bộ lọc riêng
  topics: Object.fromEntries(Object.entries(TOPICS).map(([k, t]) => [k, {
    items: [], updated: null, shown: PAGE, loadedAt: 0,
    filter: { cat: '', brand: '', lang: '', type: '', ...store.get(t.filterKey, {}) },
  }])),
  saved: store.get('saved', {}),           // id -> item
  read: new Set(store.get('read', [])),
  prevVisit: store.get('lastVisit', 0),
  // Máy đang bán
  products: [],
  shopUpdated: null,
  shopStatus: [],
  shopLoadedAt: 0,
  sf: { seg: '', type: '', brand: '', price: '', sort: 'price-asc', ...store.get('shopFilter', {}) },
  pShown: PAGE,
};
store.set('lastVisit', Date.now());
for (const t of Object.values(state.topics)) if (CAT_BY_ID[t.filter.cat] === undefined) t.filter.cat = '';
// Mảng tin đang xem: khi ở tab "Máy đang bán" thì giữ mảng máy chiếu
const topicKey = () => (TOPICS[state.view] ? state.view : 'news');
const T = () => state.topics[topicKey()];
const TC = () => TOPICS[topicKey()];

/* ---------- Tiện ích ---------- */
const fold = s => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
const rtf = new Intl.RelativeTimeFormat('vi', { numeric: 'auto' });
function timeAgo(iso) {
  const diff = (new Date(iso) - Date.now()) / 1000;
  const units = [['year', 31536000], ['month', 2592000], ['week', 604800], ['day', 86400], ['hour', 3600], ['minute', 60]];
  for (const [u, s] of units) if (Math.abs(diff) >= s) return rtf.format(Math.round(diff / s), u);
  return 'vừa xong';
}
const fmtDate = iso => new Date(iso).toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' });
const vnd = n => n.toLocaleString('vi-VN') + ' ₫';
const searchHit = text => !state.q || fold(state.q).split(/\s+/).every(w => fold(text).includes(w));

/* ---------- Tải dữ liệu ---------- */
async function getJSON(url) {
  const res = await fetch(url, { cache: 'no-cache' });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return { data: await res.json(), offline: res.headers.get('x-from-cache') === '1' };
}

async function loadNews(manual = false) {
  const key = topicKey();
  const t = state.topics[key];
  spin(true);
  try {
    const { data, offline } = await getJSON(TOPICS[key].file);
    t.items = (data.items || []).map(it => ({ ...it, topic: key }));
    t.updated = data.updated;
    t.loadedAt = Date.now();
    if (topicKey() === key) showNotice(offline ? 'Đang ngoại tuyến – hiển thị bản tin đã lưu trên máy.' : '');
    if (manual) t.shown = PAGE;
  } catch {
    if (!t.items.length && topicKey() === key) showNotice('Không tải được bản tin. Kiểm tra kết nối mạng rồi bấm nút tải lại.');
  } finally {
    spin(false);
  }
  if (topicKey() === key && state.view !== 'shop') render();
}

async function loadShop(manual = false) {
  spin(true);
  try {
    const { data, offline } = await getJSON('data/catalog.json');
    state.products = data.products || [];
    state.shopUpdated = data.updated;
    state.shopStatus = data.shops || [];
    state.shopLoadedAt = Date.now();
    showNotice(offline ? 'Đang ngoại tuyến – hiển thị giá đã lưu trên máy, có thể đã cũ.' : '');
    if (manual) state.pShown = PAGE;
  } catch {
    if (!state.products.length) showNotice('Không tải được danh sách máy. Kiểm tra kết nối mạng rồi bấm nút tải lại.');
  } finally {
    spin(false);
  }
  render();
}

const spin = on => $('#refresh').classList.toggle('spin', on);

function showNotice(msg) {
  const n = $('#notice');
  n.textContent = msg;
  n.hidden = !msg;
}

/* ---------- Chung ---------- */
function chip(label, pressed, onClick, count) {
  const b = document.createElement('button');
  b.className = 'chip';
  b.type = 'button';
  b.setAttribute('aria-pressed', String(pressed));
  b.textContent = label;
  if (count != null) {
    const n = document.createElement('span');
    n.className = 'n';
    n.textContent = count;
    b.append(n);
  }
  b.addEventListener('click', onClick);
  return b;
}

function chipRow(el, allLabel, list, current, counts, onPick) {
  el.replaceChildren(
    chip(allLabel, !current, () => onPick('')),
    ...list.map(v => chip(v, current === v, () => onPick(current === v ? '' : v), counts[v] || 0)),
  );
}

function moreButton(after, remaining, onClick) {
  document.querySelector('.more')?.remove();
  if (remaining <= 0) return;
  const more = document.createElement('button');
  more.className = 'more';
  more.textContent = `Xem thêm (${remaining})`;
  more.addEventListener('click', onClick);
  after.after(more);
}

function setView(view) {
  state.view = view;
  store.set('view', view);
  document.querySelectorAll('.tab').forEach(t => t.setAttribute('aria-pressed', String(t.dataset.view === view)));
  const shop = view === 'shop';
  const projector = view === 'news' || shop;
  document.querySelector('.tabbar').hidden = !projector;
  document.body.classList.toggle('has-tabbar', projector);
  $('#section-name').textContent = SECTION_NAME[view] || '';
  document.querySelectorAll('.menu-item, .menu-sub').forEach(b => {
    const on = b.classList.contains('menu-sub') ? b.dataset.view === view
      : b.dataset.view === view || (b.dataset.view === 'news' && projector);
    b.setAttribute('aria-current', String(on));
  });
  $('#news-filters').hidden = shop;
  $('#shop-filters').hidden = !shop;
  $('#list').hidden = shop;
  $('#products').hidden = !shop;
  $('#q').placeholder = shop ? 'Tìm máy: tên, model, hãng…' : TC().search;
  $('#refresh').setAttribute('aria-label', shop ? 'Tải lại danh sách máy' : TC().reload);
  showNotice('');
  if (shop && !state.shopLoadedAt) loadShop();
  else if (!shop && !T().loadedAt) loadNews();
  else render();
  window.scrollTo({ top: 0 });
}

function render() {
  if (state.view === 'shop') renderShop();
  else renderNews();
}

/* =================== BẢN TIN =================== */
function pool() {
  return T().filter.cat === 'saved'
    ? Object.values(state.saved).filter(it => (it.topic || 'news') === topicKey())
      .sort((a, b) => b.published.localeCompare(a.published))
    : T().items;
}

function inCat(it, cat) {
  if (!cat || cat === 'saved') return true;
  if (cat === 'official') return !!it.official;
  return it.category === cat;
}

function matches(it, { ignoreBrand = false, ignoreCat = false, ignoreType = false } = {}) {
  const f = T().filter;
  if (!ignoreCat && !inCat(it, f.cat)) return false;
  if (!ignoreType && f.type && !(it.types || []).includes(f.type)) return false;
  if (!ignoreBrand && f.brand && !(it.brands || []).includes(f.brand)) return false;
  if (f.lang && it.lang !== f.lang) return false;
  return searchHit(`${it.title} ${it.summary} ${it.site} ${(it.brands || []).join(' ')}`);
}

function setFilter(patch) {
  Object.assign(T().filter, patch);
  store.set(TC().filterKey, T().filter);
  T().shown = PAGE;
  renderNews();
  window.scrollTo({ top: 0 });
}

function renderNewsChips() {
  $('#cats').replaceChildren(...CATS.map(c => {
    const count = c.id === 'saved'
      ? savedCount()
      : T().items.filter(it => matches(it, { ignoreCat: true }) && inCat(it, c.id)).length;
    // Ẩn chủ đề mà mảng này không có tin nào (như "Từ hãng" bên kính, "GitHub" bên máy chiếu)
    if (c.id && c.id !== 'saved' && T().filter.cat !== c.id && T().loadedAt && !count && !T().items.some(it => inCat(it, c.id))) return null;
    return chip(c.label, T().filter.cat === c.id, () => setFilter({ cat: c.id }), count);
  }).filter(Boolean));

  const tCounts = {};
  for (const it of pool()) if (matches(it, { ignoreType: true })) for (const t of it.types || []) tCounts[t] = (tCounts[t] || 0) + 1;
  chipRow($('#types'), TC().typeAll, TC().types.filter(t => tCounts[t] || T().filter.type === t),
    T().filter.type, tCounts, v => setFilter({ type: v }));

  const counts = {};
  for (const it of pool()) if (matches(it, { ignoreBrand: true })) for (const b of it.brands || []) counts[b] = (counts[b] || 0) + 1;
  if (T().filter.brand && !counts[T().filter.brand]) counts[T().filter.brand] = 0;
  const brands = Object.keys(counts).sort((a, b) => counts[b] - counts[a] || a.localeCompare(b));
  chipRow($('#brands'), 'Mọi hãng', brands, T().filter.brand, counts, v => setFilter({ brand: v }));
  $('#lang').value = T().filter.lang;
}

function placeholderText(it) {
  return (it.brands && it.brands.join(' · ')) || it.site || TC().fallback;
}

const savedCount = () => Object.values(state.saved).filter(it => (it.topic || 'news') === topicKey()).length;

function card(it) {
  const node = $('#card-tpl').content.firstElementChild.cloneNode(true);
  node.style.setProperty('--cat-color', `var(--c-${it.category || 'tin-khac'})`);
  if (state.read.has(it.id)) node.classList.add('is-read');

  const a = node.querySelector('.card-link');
  a.href = it.link;
  a.addEventListener('click', () => markRead(it, node));

  const thumb = node.querySelector('.thumb');
  const setPlaceholder = () => {
    thumb.classList.add('placeholder');
    const s = document.createElement('span');
    s.textContent = placeholderText(it);
    thumb.prepend(s);
  };
  if (it.image) {
    const img = new Image();
    img.loading = 'lazy';
    img.decoding = 'async';
    img.referrerPolicy = 'no-referrer';
    img.alt = '';
    img.onerror = () => { img.remove(); setPlaceholder(); };
    img.src = it.image;
    thumb.append(img);
  } else {
    setPlaceholder();
  }
  if (state.prevVisit && new Date(it.published).getTime() > state.prevVisit && !state.read.has(it.id)) {
    const flag = document.createElement('span');
    flag.className = 'new-flag';
    flag.textContent = 'Mới';
    thumb.append(flag);
  }

  node.querySelector('.badge').textContent = (CAT_BY_ID[it.category] || {}).short || 'Tin';
  const site = node.querySelector('.site');
  site.textContent = it.site;
  if (it.official) {
    const o = document.createElement('span');
    o.className = 'official';
    o.textContent = '✓ Từ hãng';
    site.before(o);
  }
  const t = node.querySelector('time');
  t.dateTime = it.published;
  t.textContent = timeAgo(it.published);
  t.title = fmtDate(it.published);
  node.querySelector('.title').textContent = it.title;
  node.querySelector('.summary').textContent = it.summary || '';
  node.querySelector('.tags').textContent = [...(it.brands || []), ...(it.types || []), it.lang === 'vi' ? 'Tiếng Việt' : 'English'].join(' · ');

  const tr = node.querySelector('.translate');
  if (it.lang === 'vi') tr.remove();
  else tr.addEventListener('click', () => {
    const text = it.title + (it.summary ? '\n\n' + it.summary : '');
    window.open('https://translate.google.com/?sl=auto&tl=vi&op=translate&text=' + encodeURIComponent(text), '_blank', 'noopener');
  });

  node.querySelector('.share').addEventListener('click', () => share(it.title, it.link));

  const save = node.querySelector('.save');
  const paintSave = () => {
    const on = !!state.saved[it.id];
    save.setAttribute('aria-pressed', String(on));
    save.title = on ? 'Bỏ lưu' : 'Lưu';
    save.querySelector('.save-path').setAttribute('d', on
      ? 'M17 3H7c-1.1 0-2 .9-2 2v16l7-3 7 3V5c0-1.1-.9-2-2-2z'
      : 'M17 3H7c-1.1 0-2 .9-2 2v16l7-3 7 3V5c0-1.1-.9-2-2-2zm0 15-5-2.18L7 18V5h10v13z');
  };
  paintSave();
  save.addEventListener('click', () => {
    if (state.saved[it.id]) delete state.saved[it.id];
    else state.saved[it.id] = it;
    store.set('saved', state.saved);
    paintSave();
    renderNewsChips();
    if (T().filter.cat === 'saved') renderNewsList();
  });
  return node;
}

async function share(title, url) {
  try {
    if (navigator.share) await navigator.share({ title, url });
    else { await navigator.clipboard.writeText(url); toast('Đã chép liên kết'); }
  } catch { /* người dùng huỷ */ }
}

function markRead(it, node) {
  state.read.add(it.id);
  node.classList.add('is-read');
  node.querySelector('.new-flag')?.remove();
  store.set('read', [...state.read].slice(-2000));
}

function renderNewsList() {
  const list = pool().filter(it => matches(it));
  const frag = document.createDocumentFragment();
  const t = T();
  for (const it of list.slice(0, t.shown)) frag.append(card(it));
  const grid = $('#list');
  grid.replaceChildren(frag);
  moreButton(grid, list.length - t.shown, () => { t.shown += PAGE; renderNewsList(); });
  const empty = $('#empty');
  empty.hidden = list.length > 0 || !t.loadedAt;
  empty.textContent = t.filter.cat === 'saved' && !savedCount()
    ? 'Chưa lưu tin nào. Bấm biểu tượng dấu trang trên một tin để lưu lại.'
    : 'Không có tin nào khớp bộ lọc.';
}

function renderNews() {
  const t = T();
  $('#updated').textContent = t.updated
    ? `Cập nhật ${timeAgo(t.updated)} · ${t.items.length} tin`
    : 'Đang tải…';
  renderNewsChips();
  renderNewsList();
}

/* =================== MÁY ĐANG BÁN =================== */
function priceIn(p, range) {
  if (!range) return true;
  if (p.min_price == null) return false;
  const [lo, hi] = range.split('-').map(x => (x === '' ? null : Number(x) * 1e6));
  return (lo == null || p.min_price >= lo) && (hi == null || p.min_price < hi);
}

function pMatches(p, { ignoreSeg = false, ignoreType = false, ignoreBrand = false } = {}) {
  const f = state.sf;
  if (!ignoreSeg && f.seg && p.segment !== f.seg) return false;
  if (!ignoreType && f.type && !(p.types || []).includes(f.type) && p.resolution !== f.type) return false;
  if (!ignoreBrand && f.brand && p.brand !== f.brand) return false;
  if (!priceIn(p, f.price)) return false;
  return searchHit(`${p.name} ${p.name_long || ''} ${p.brand} ${p.offers.map(o => o.name).join(' ')}`);
}

function setShopFilter(patch) {
  Object.assign(state.sf, patch);
  store.set('shopFilter', state.sf);
  state.pShown = PAGE;
  renderShop();
  window.scrollTo({ top: 0 });
}

function discount(p) {
  const best = p.offers[0];
  return best.price && best.old_price && best.old_price > best.price ? Math.round((1 - best.price / best.old_price) * 100) : 0;
}

// Máy "Liên hệ" (không có giá) luôn xếp cuối khi sắp theo giá
const NOPRICE = Number.MAX_SAFE_INTEGER;
const SORTS = {
  'price-asc': (a, b) => (a.min_price ?? NOPRICE) - (b.min_price ?? NOPRICE),
  'price-desc': (a, b) => (b.min_price ?? -1) - (a.min_price ?? -1),
  lumens: (a, b) => (b.lumens || 0) - (a.lumens || 0),
  discount: (a, b) => discount(b) - discount(a),
  name: (a, b) => (a.brand + a.name).localeCompare(b.brand + b.name, 'vi'),
};

function renderShopChips() {
  const segCounts = {};
  for (const p of state.products) if (pMatches(p, { ignoreSeg: true })) segCounts[p.segment] = (segCounts[p.segment] || 0) + 1;
  $('#segs').replaceChildren(
    chip('Tất cả', !state.sf.seg, () => setShopFilter({ seg: '' }), Object.values(segCounts).reduce((a, b) => a + b, 0)),
    ...SEGMENTS.map(s => chip(s, state.sf.seg === s, () => setShopFilter({ seg: state.sf.seg === s ? '' : s }), segCounts[s] || 0)),
  );

  const tCounts = {};
  for (const p of state.products) if (pMatches(p, { ignoreType: true })) {
    for (const t of new Set([...(p.types || []), p.resolution === 'Full HD' ? 'Full HD' : null].filter(Boolean))) tCounts[t] = (tCounts[t] || 0) + 1;
  }
  const typeList = [...TYPES.slice(0, 5), 'Full HD', ...TYPES.slice(5)].filter(t => tCounts[t] || state.sf.type === t);
  chipRow($('#ptypes'), 'Mọi loại máy', typeList, state.sf.type, tCounts, v => setShopFilter({ type: v }));

  const bCounts = {};
  for (const p of state.products) if (pMatches(p, { ignoreBrand: true })) bCounts[p.brand] = (bCounts[p.brand] || 0) + 1;
  if (state.sf.brand && !bCounts[state.sf.brand]) bCounts[state.sf.brand] = 0;
  const brands = Object.keys(bCounts).sort((a, b) => bCounts[b] - bCounts[a] || a.localeCompare(b));
  chipRow($('#pbrands'), 'Mọi hãng', brands, state.sf.brand, bCounts, v => setShopFilter({ brand: v }));

  $('#price').value = state.sf.price;
  $('#sort').value = state.sf.sort;
}

function productCard(p) {
  const node = $('#product-tpl').content.firstElementChild.cloneNode(true);
  const img = node.querySelector('img');
  if (p.image) {
    img.src = p.image;
    img.alt = p.name;
    img.onerror = () => img.remove();
  } else img.remove();
  node.querySelector('.p-brand').textContent = p.brand;
  node.querySelector('.p-name').textContent = p.name;

  const specs = node.querySelector('.p-specs');
  const add = (txt, cls) => { const s = document.createElement('span'); s.textContent = txt; if (cls) s.className = cls; specs.append(s); };
  add(p.segment.split(' / ')[0], 'seg');
  if (p.resolution) add(p.resolution);
  if (p.lumens) add(`${p.lumens.toLocaleString('vi-VN')} ${p.lumen_unit ? p.lumen_unit + ' ' : ''}lumen`);
  for (const t of (p.types || []).filter(t => t !== p.resolution && !SEGMENTS.includes(t)).slice(0, 3)) add(t);

  const best = p.offers[0];
  const price = node.querySelector('.p-price');
  const priced = p.offers.filter(o => o.in_stock && o.price).length;
  price.querySelector('b').textContent = best.price
    ? (priced > 1 ? 'từ ' : '') + vnd(best.price) + (best.in_stock ? '' : ' (hết hàng)')
    : 'Liên hệ để biết giá';
  const off = discount(p);
  if (off) {
    price.querySelector('s').textContent = vnd(best.old_price);
    price.querySelector('.off').textContent = `-${off}%`;
  }

  const ul = node.querySelector('.p-offers');
  p.offers.forEach((o, i) => {
    const li = document.createElement('li');
    if (i === 0 && p.offers.length > 1) li.className = 'best';
    const a = document.createElement('a');
    a.href = o.url;
    a.target = '_blank';
    a.rel = 'noopener';
    const shop = document.createElement('span');
    shop.className = 'shop';
    shop.textContent = o.shop;
    const notes = [];
    if (!o.in_stock) notes.push('hết hàng');
    if (o.checked && Date.now() - new Date(o.checked) > STALE_PRICE_MS) {
      const d = new Date(o.checked);
      notes.push(`giá ngày ${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}`);
    }
    if (notes.length) {
      const sm = document.createElement('small');
      sm.textContent = ' · ' + notes.join(' · ');
      shop.append(sm);
    }
    const pr = document.createElement('span');
    pr.className = 'pr';
    pr.textContent = o.price ? vnd(o.price) : 'Liên hệ';
    a.append(shop, pr);
    li.append(a);
    ul.append(li);
  });
  return node;
}

function renderShop() {
  const ok = state.shopStatus.filter(s => s.ok).map(s => s.name);
  const bad = state.shopStatus.filter(s => !s.ok).map(s => s.name);
  $('#updated').textContent = state.shopUpdated
    ? `Giá cập nhật ${timeAgo(state.shopUpdated)} · ${state.products.length} máy · ${ok.join(', ')}`
      + (bad.length ? ` · giá cũ: ${bad.join(', ')}` : '')
    : 'Đang tải…';
  renderShopChips();
  const list = state.products.filter(p => pMatches(p)).sort(SORTS[state.sf.sort] || SORTS['price-asc']);
  const grid = $('#products');
  const frag = document.createDocumentFragment();
  for (const p of list.slice(0, state.pShown)) frag.append(productCard(p));
  grid.replaceChildren(frag);
  moreButton(grid, list.length - state.pShown, () => { state.pShown += PAGE; renderShop(); });
  const empty = $('#empty');
  empty.hidden = list.length > 0 || !state.shopLoadedAt;
  empty.textContent = 'Không có máy nào khớp bộ lọc.';
}

/* ---------- Sự kiện ---------- */
let toastTimer;
function toast(msg) {
  showNotice(msg);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => showNotice(''), 2000);
}

let qTimer;
$('#q').addEventListener('input', e => {
  clearTimeout(qTimer);
  qTimer = setTimeout(() => { state.q = e.target.value.trim(); T().shown = PAGE; state.pShown = PAGE; render(); }, 150);
});
$('#lang').addEventListener('change', e => setFilter({ lang: e.target.value }));
$('#price').addEventListener('change', e => setShopFilter({ price: e.target.value }));
$('#sort').addEventListener('change', e => setShopFilter({ sort: e.target.value }));
$('#refresh').addEventListener('click', () => (state.view === 'shop' ? loadShop(true) : loadNews(true)));
document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => setView(t.dataset.view)));

/* ---------- Menu trái ---------- */
function openDrawer(open) {
  $('#drawer').hidden = !open;
  $('#menu-btn').setAttribute('aria-expanded', String(open));
  if (open) document.querySelector('.menu-item[aria-current="true"], .menu-sub[aria-current="true"]')?.focus();
}
$('#menu-btn').addEventListener('click', () => openDrawer(true));
$('#drawer').addEventListener('click', e => {
  const item = e.target.closest('[data-view]');
  if (item) { openDrawer(false); if (item.dataset.view !== state.view) setView(item.dataset.view); }
  else if (e.target.closest('[data-close]')) openDrawer(false);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#drawer').hidden) openDrawer(false); });
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'visible') return;
  if (state.view !== 'shop' && Date.now() - T().loadedAt > STALE_MS) loadNews();
  if (state.view === 'shop' && Date.now() - state.shopLoadedAt > STALE_MS) loadShop();
});

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}

setView(state.view === 'shop' || TOPICS[state.view] ? state.view : 'news');
