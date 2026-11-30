/* SONYRA Mini App */
const tg = window.Telegram?.WebApp;
if (tg) { tg.ready(); tg.expand(); tg.setHeaderColor?.('#0a0e1a'); tg.setBackgroundColor?.('#0a0e1a'); }

const API = location.origin;
const headers = {};
if (tg?.initData) headers['Authorization'] = 'tma ' + tg.initData;

async function api(path, opts = {}) {
  const r = await fetch(API + path, { headers, ...opts });
  if (!r.ok) throw new Error('API ' + r.status);
  return r.json();
}
const haptic = () => tg?.HapticFeedback?.impactOccurred?.('light');

function toast(msg, ms = 2200) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.remove('hidden');
  clearTimeout(t._tm);
  t._tm = setTimeout(() => t.classList.add('hidden'), ms);
}

/* ---------- IndexedDB (offline) ---------- */
function idb() {
  return new Promise((res, rej) => {
    const q = indexedDB.open('sonyra-offline', 1);
    q.onupgradeneeded = e => e.target.result.createObjectStore('tracks');
    q.onsuccess = e => res(e.target.result);
    q.onerror = () => rej(q.error);
  });
}
async function saveOffline(id, blob) {
  const db = await idb();
  await new Promise((res, rej) => {
    const tx = db.transaction('tracks', 'readwrite');
    tx.objectStore('tracks').put(blob, id);
    tx.oncomplete = res; tx.onerror = () => rej(tx.error);
  });
}
async function getOffline(id) {
  const db = await idb();
  return new Promise(res => {
    const tx = db.transaction('tracks', 'readonly');
    const rq = tx.objectStore('tracks').get(id);
    rq.onsuccess = () => res(rq.result || null);
    rq.onerror = () => res(null);
  });
}
async function offlineKeys() {
  const db = await idb();
  return new Promise(res => {
    const tx = db.transaction('tracks', 'readonly');
    const rq = tx.objectStore('tracks').getAllKeys();
    rq.onsuccess = () => res(rq.result || []);
    rq.onerror = () => res([]);
  });
}

/* ---------- state ---------- */
let tracks = [], artists = [], queue = [], qi = -1, shuffle = false;
let offlineSet = new Set();
const audio = document.getElementById('audio');
let sleepTimer = null;

async function boot() {
  try {
    [tracks, artists] = await Promise.all([api('/api/tracks'), api('/api/artists')]);
  } catch (e) { toast('خطا در دریافت داده‌ها'); return; }
  offlineSet = new Set(await offlineKeys());
  queue = tracks.map(t => t.id);
  renderTab('home');
}

/* ---------- rendering ---------- */
const content = document.getElementById('content');

function trackCard(t, i) {
  const playing = queue[qi] === t.id;
  return `
  <div class="track-card ${playing ? 'playing' : ''}" data-play="${t.id}">
    <div class="track-num">${playing ? '♫' : i + 1}</div>
    <div class="track-info">
      <div class="track-title">${esc(t.title)}</div>
      <div class="track-sub">${esc(t.artist || 'SONYRA')} • ${t.plays || 0} پخش${offlineSet.has(t.id) ? ' • 📥 آفلاین' : ''}</div>
    </div>
    <div class="track-actions">
      <button class="icon-btn small" data-fav="${t.id}">${t.favorite ? '❤️' : '🤍'}</button>
    </div>
  </div>`;
}

function esc(s) { const d = document.createElement('div'); d.textContent = s ?? ''; return d.innerHTML; }

function renderTab(tab) {
  document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  if (tab === 'home') {
    content.innerHTML = '<div class="section-title">🔥 تازه‌ترین ترک‌ها</div>' +
      (tracks.length ? tracks.map(trackCard).join('') : '<div class="empty">هنوز ترکی نیست 🎵</div>');
  } else if (tab === 'artists') {
    content.innerHTML = '<div class="section-title">🎤 آرتیست‌ها</div>' + (artists.length ? artists.map(a => `
      <div class="chip"><div><b>${esc(a.name)}</b> — ${a.tracks} ترک</div>
      <button class="follow-btn ${a.following ? 'on' : ''}" data-follow="${a.id}">${a.following ? 'فالو شده ✓' : '+ فالو'}</button></div>`).join('')
      : '<div class="empty">آرتیستی ثبت نشده</div>');
  } else if (tab === 'fav') {
    const favs = tracks.filter(t => t.favorite);
    content.innerHTML = '<div class="section-title">❤️ علاقه‌مندی‌ها</div>' +
      (favs.length ? favs.map(trackCard).join('') : '<div class="empty">لیستت خالیه</div>');
  } else if (tab === 'offline') {
    const offs = tracks.filter(t => offlineSet.has(t.id));
    content.innerHTML = '<div class="section-title">📥 دانلودهای آفلاین (روی گوشی خودت)</div>' +
      (offs.length ? offs.map(trackCard).join('') : '<div class="empty">هنوز چیزی دانلود نکردی — با دکمه 📥 در پلیر</div>');
  } else if (tab === 'search') {
    content.innerHTML = '<input id="searchBox" class="search-box" placeholder="نام ترک یا آرتیست...">' +
      '<div id="searchRes"></div>';
    const box = document.getElementById('searchBox');
    box.oninput = () => {
      const q = box.value.trim().toLowerCase();
      const res = tracks.filter(t => t.title.toLowerCase().includes(q) || (t.artist || '').toLowerCase().includes(q));
      document.getElementById('searchRes').innerHTML = res.map(trackCard).join('') || '<div class="empty">چیزی پیدا نشد</div>';
    };
  }
  bindCards();
}

function bindCards() {
  content.querySelectorAll('[data-play]').forEach(el => {
    el.onclick = e => { if (e.target.closest('[data-fav]')) return; playById(+el.dataset.play); };
  });
  content.querySelectorAll('[data-fav]').forEach(el => {
    el.onclick = async e => {
      e.stopPropagation(); haptic();
      const id = +el.dataset.fav;
      const r = await api(`/api/tracks/${id}/favorite`, { method: 'POST' });
      const t = tracks.find(x => x.id === id); if (t) t.favorite = r.favorite;
      toast(r.favorite ? '❤️ ذخیره شد' : 'حذف شد');
      const active = document.querySelector('.tab.active')?.dataset.tab || 'home';
      renderTab(active);
    };
  });
  content.querySelectorAll('[data-follow]').forEach(el => {
    el.onclick = async () => {
      haptic();
      const id = +el.dataset.follow;
      const r = await api(`/api/artists/${id}/follow`, { method: 'POST' });
      const a = artists.find(x => x.id === id); if (a) a.following = r.following;
      toast(r.following ? '🎤 فالو شد!' : 'آنفالو شد');
      renderTab('artists');
    };
  });
}

document.querySelectorAll('.tab').forEach(b => b.onclick = () => { haptic(); renderTab(b.dataset.tab); });

/* ---------- player ---------- */
const player = document.getElementById('player');

async function playById(id) {
  haptic();
  if (!queue.includes(id)) queue.unshift(id);
  qi = queue.indexOf(id);
  await loadAndPlay();
}

async function loadAndPlay() {
  const id = queue[qi];
  const t = tracks.find(x => x.id === id);
  if (!t) return;
  player.classList.remove('hidden');
  document.getElementById('tTitle').textContent = t.title;
  document.getElementById('tArtist').textContent = t.artist || 'SONYRA';
  updateLikeBtn(t);

  let src = t.url;
  const local = await getOffline(id);
  if (local) src = URL.createObjectURL(local);

  audio.src = src;
  try { await audio.play(); } catch (e) { /* user gesture needed */ }
  api(`/api/tracks/${id}/play`, { method: 'POST' }).catch(() => {});
  renderTab(document.querySelector('.tab.active')?.dataset.tab || 'home');
}

function next() {
  if (!queue.length) return;
  qi = shuffle ? Math.floor(Math.random() * queue.length) : (qi + 1) % queue.length;
  loadAndPlay();
}
function prev() {
  if (!queue.length) return;
  qi = (qi - 1 + queue.length) % queue.length;
  loadAndPlay();
}

function updateLikeBtn(t) {
  document.getElementById('likeBtn').textContent = t.favorite ? '❤️' : '🤍';
}

document.getElementById('playBtn').onclick = () => {
  haptic();
  if (audio.paused) audio.play(); else audio.pause();
};
audio.onplay = () => document.getElementById('playBtn').textContent = '⏸';
audio.onpause = () => document.getElementById('playBtn').textContent = '▶';
audio.onended = () => next();
audio.ontimeupdate = () => {
  if (audio.duration) document.getElementById('progress').style.width = (audio.currentTime / audio.duration * 100) + '%';
};
document.getElementById('nextBtn').onclick = () => { haptic(); next(); };
document.getElementById('prevBtn').onclick = () => { haptic(); prev(); };
document.getElementById('shuffleBtn').onclick = e => {
  shuffle = !shuffle;
  e.currentTarget.style.opacity = shuffle ? '1' : '.5';
  toast(shuffle ? '🔀 شافل روشن' : 'شافل خاموش');
};

document.getElementById('likeBtn').onclick = async () => {
  const id = queue[qi]; if (id == null) return;
  const r = await api(`/api/tracks/${id}/favorite`, { method: 'POST' });
  const t = tracks.find(x => x.id === id); if (t) { t.favorite = r.favorite; updateLikeBtn(t); }
  toast(r.favorite ? '❤️ ذخیره شد' : 'حذف شد');
};

document.getElementById('dlBtn').onclick = async () => {
  const id = queue[qi]; if (id == null) return;
  if (offlineSet.has(id)) { toast('قبلاً دانلود شده 📥'); return; }
  toast('⏳ در حال دانلود...');
  const t = tracks.find(x => x.id === id);
  try {
    const r = await fetch(t.url);
    const blob = await r.blob();
    await saveOffline(id, blob);
    offlineSet.add(id);
    toast('📥 برای پخش آفلاین ذخیره شد');
    renderTab(document.querySelector('.tab.active')?.dataset.tab || 'home');
  } catch (e) { toast('⚠️ دانلود ناموفق بود'); }
};

/* sleep timer */
const sleepModal = document.getElementById('sleepModal');
document.getElementById('sleepBtn').onclick = () => sleepModal.classList.remove('hidden');
document.getElementById('sleepClose').onclick = () => sleepModal.classList.add('hidden');
sleepModal.querySelectorAll('[data-min]').forEach(b => b.onclick = () => {
  const min = +b.dataset.min;
  clearTimeout(sleepTimer); sleepTimer = null;
  if (min === 0) { toast('تایمر لغو شد'); }
  else {
    sleepTimer = setTimeout(() => { audio.pause(); toast('😴 تایمر خواب — پخش متوقف شد'); }, min * 60000);
    toast(`⏱ بعد از ${min} دقیقه می‌ایسته`);
  }
  sleepModal.classList.add('hidden');
});

/* profile */
document.getElementById('profileBtn').onclick = async () => {
  try {
    const me = await api('/api/me');
    toast(`👤 ${me.name} — ❤️ ${me.favorites} | 🎤 ${me.following}`);
  } catch (e) { toast('👤 پروفایل'); }
};

boot();
