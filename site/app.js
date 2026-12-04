'use strict';

const CATS = [
  { id: '', label: 'Tất cả' },
  { id: 'ra-mat', label: 'Sắp ra mắt & mới', short: 'Ra mắt' },
  { id: 'danh-gia', label: 'Đánh giá', short: 'Đánh giá' },
  { id: 'tu-van', label: 'Tư vấn mua', short: 'Tư vấn' },
  { id: 'khuyen-mai', label: 'Khuyến mãi', short: 'Khuyến mãi' },
  { id: 'tin-khac', label: 'Khác', short: 'Tin khác' },
  { id: 'saved', label: 'Đã lưu' },
];
const CAT_BY_ID = Object.fromEntries(CATS.map(c => [c.id, c]));
// Cùng thứ tự với TYPES trong scripts/fetch_news.py
const TYPES = ['Siêu gần (UST)', 'Chiếu gần', 'Chiếu xa', '4K', '8K', 'Laser', 'Mini / di động',
  'Rạp gia đình', 'Gaming', 'Văn phòng / giáo dục', 'Trình chiếu lớn'];
const PAGE = 30;
const STALE_MS = 30 * 60 * 1000;

const $ = s => document.querySelector(s);
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('pn.' + k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem('pn.' + k, JSON.stringify(v)); },
};

const state = {
  items: [],
  updated: null,
  filter: { cat: '', brand: '', lang: '', type: '', ...store.get('filter', {}) },
  q: '',
  shown: PAGE,
  saved: store.get('saved', {}),           // id -> item
  read: new Set(store.get('read', [])),
  prevVisit: store.get('lastVisit', 0),
  loadedAt: 0,
};
store.set('lastVisit', Date.now());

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

/* ---------- Tải dữ liệu ---------- */
async function load(manual = false) {
  const btn = $('#refresh');
  btn.classList.add('spin');
  try {
    const res = await fetch('data/feed.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    const offline = res.headers.get('x-from-cache') === '1';
    state.items = data.items || [];
    state.updated = data.updated;
    state.loadedAt = Date.now();
    showNotice(offline ? 'Đang ngoại tuyến – hiển thị bản tin đã lưu trên máy.' : '');
    if (manual) state.shown = PAGE;
  } catch (e) {
    if (!state.items.length) showNotice('Không tải được bản tin. Kiểm tra kết nối mạng rồi bấm nút tải lại.');
  } finally {
    btn.classList.remove('spin');
  }
  renderAll();
}

function showNotice(msg) {
  const n = $('#notice');
  n.textContent = msg;
  n.hidden = !msg;
}

/* ---------- Bộ lọc ---------- */
function pool() {
  return state.filter.cat === 'saved'
    ? Object.values(state.saved).sort((a, b) => b.published.localeCompare(a.published))
    : state.items;
}

function matches(it, { ignoreBrand = false, ignoreCat = false, ignoreType = false } = {}) {
  const f = state.filter;
  if (!ignoreCat && f.cat && f.cat !== 'saved' && it.category !== f.cat) return false;
  if (!ignoreType && f.type && !(it.types || []).includes(f.type)) return false;
  if (!ignoreBrand && f.brand && !(it.brands || []).includes(f.brand)) return false;
  if (f.lang && it.lang !== f.lang) return false;
  if (state.q) {
    const hay = fold(`${it.title} ${it.summary} ${it.site} ${(it.brands || []).join(' ')}`);
    if (!fold(state.q).split(/\s+/).every(w => hay.includes(w))) return false;
  }
  return true;
}

function setFilter(patch) {
  Object.assign(state.filter, patch);
  store.set('filter', state.filter);
  state.shown = PAGE;
  renderAll();
  window.scrollTo({ top: 0 });
}

/* ---------- Hiển thị ---------- */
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

function renderChips() {
  const cats = $('#cats');
  cats.replaceChildren(...CATS.map(c => {
    const count = c.id === 'saved'
      ? Object.keys(state.saved).length
      : state.items.filter(it => matches(it, { ignoreCat: true }) && (!c.id || it.category === c.id)).length;
    return chip(c.label, state.filter.cat === c.id, () => setFilter({ cat: c.id }), count);
  }));

  const tCounts = {};
  for (const it of pool()) if (matches(it, { ignoreType: true })) for (const t of it.types || []) tCounts[t] = (tCounts[t] || 0) + 1;
  const types = TYPES.filter(t => tCounts[t] || state.filter.type === t);
  $('#types').replaceChildren(
    chip('Mọi loại máy', !state.filter.type, () => setFilter({ type: '' })),
    ...types.map(t => chip(t, state.filter.type === t, () => setFilter({ type: state.filter.type === t ? '' : t }), tCounts[t] || 0)),
  );

  const counts = {};
  for (const it of pool()) if (matches(it, { ignoreBrand: true })) for (const b of it.brands || []) counts[b] = (counts[b] || 0) + 1;
  if (state.filter.brand && !counts[state.filter.brand]) counts[state.filter.brand] = 0;
  const brands = Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  $('#brands').replaceChildren(
    chip('Mọi hãng', !state.filter.brand, () => setFilter({ brand: '' })),
    ...brands.map(([b, n]) => chip(b, state.filter.brand === b, () => setFilter({ brand: state.filter.brand === b ? '' : b }), n)),
  );
  $('#lang').value = state.filter.lang;
}

function placeholderText(it) {
  return (it.brands && it.brands.join(' · ')) || it.site || 'Máy chiếu';
}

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
  node.querySelector('.site').textContent = it.site;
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

  node.querySelector('.share').addEventListener('click', async () => {
    try {
      if (navigator.share) await navigator.share({ title: it.title, url: it.link });
      else { await navigator.clipboard.writeText(it.link); toast('Đã chép liên kết'); }
    } catch { /* người dùng huỷ */ }
  });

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
    renderChips();
    if (state.filter.cat === 'saved') renderList();
  });
  return node;
}

function markRead(it, node) {
  state.read.add(it.id);
  node.classList.add('is-read');
  node.querySelector('.new-flag')?.remove();
  store.set('read', [...state.read].slice(-2000));
}

function renderList() {
  const list = pool().filter(it => matches(it));
  const frag = document.createDocumentFragment();
  for (const it of list.slice(0, state.shown)) frag.append(card(it));
  const grid = $('#list');
  grid.replaceChildren(frag);
  document.querySelector('.more')?.remove();
  if (list.length > state.shown) {
    const more = document.createElement('button');
    more.className = 'more';
    more.textContent = `Xem thêm (${list.length - state.shown})`;
    more.addEventListener('click', () => { state.shown += PAGE; renderList(); });
    grid.after(more);
  }
  const empty = $('#empty');
  empty.hidden = list.length > 0;
  empty.textContent = state.filter.cat === 'saved' && !Object.keys(state.saved).length
    ? 'Chưa lưu tin nào. Bấm biểu tượng dấu trang trên một tin để lưu lại.'
    : 'Không có tin nào khớp bộ lọc.';
}

function renderAll() {
  $('#updated').textContent = state.updated
    ? `Cập nhật ${timeAgo(state.updated)} · ${state.items.length} tin`
    : 'Chưa có dữ liệu';
  renderChips();
  renderList();
}

let toastTimer;
function toast(msg) {
  showNotice(msg);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => showNotice(''), 2000);
}

/* ---------- Sự kiện ---------- */
let qTimer;
$('#q').addEventListener('input', e => {
  clearTimeout(qTimer);
  qTimer = setTimeout(() => { state.q = e.target.value.trim(); state.shown = PAGE; renderAll(); }, 150);
});
$('#lang').addEventListener('change', e => setFilter({ lang: e.target.value }));
$('#refresh').addEventListener('click', () => load(true));
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && Date.now() - state.loadedAt > STALE_MS) load();
});

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}

load();
