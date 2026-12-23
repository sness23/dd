// dikdik.me v0 — Phase 3: YouTube IFrame playback.
//
// Single recycled YT.Player. Mute-by-default + autoplay (required for
// mobile Safari). First user interaction (any swipe or tap) unmutes.
// After unmute, taps toggle pause/play.

const SOM_URL = "../data/som.json";
const BOOKMARKS_URL = "../data/bookmarks.json";
const ATLAS_URL = "../data/atlas.jpg";
const TEXT_META_URL = "../data/text_embeddings.json";
const TEXT_BIN_URL  = "../data/text_embeddings.bin";
const TRANSFORMERS_ESM =
  "https://esm.sh/@xenova/transformers@2.17.2";
const LS_KEY = "dikdik-pos";
const SWIPE_THRESHOLD = 40;       // px before a swipe counts
const TAP_MAX_MOVE = 10;          // px of finger drift still considered a tap
const TAP_MAX_TIME = 350;         // ms for a tap
const PINCH_THRESHOLD = 60;       // px change in finger distance

const els = {
  root:       document.getElementById("root"),
  focused:    document.getElementById("focused"),
  map:        document.getElementById("map"),
  thumb:      document.getElementById("thumb"),
  playerWrap: document.getElementById("player-wrap"),
  audioHint:  document.getElementById("audio-hint"),
  bookmark:   document.getElementById("bookmark-badge"),
  title:      document.getElementById("title"),
  tags:       document.getElementById("tags"),
  pos:        document.getElementById("pos"),
  hint:       document.getElementById("hint"),
  searchTgl:  document.getElementById("search-toggle"),
  searchOv:   document.getElementById("search-overlay"),
  searchIn:   document.getElementById("search-input"),
  searchSt:   document.getElementById("search-status"),
  helpOv:     document.getElementById("help-overlay"),
};

let som = null;       // { grid: [H, W], cells: [{x, y, youtube_id, title, tags}, ...] }
let cellByXY = null;  // Map "x,y" -> cell
let pos = { x: 0, y: 0 };
let mode = "focused"; // "focused" | "map"
const imgCache = new Map(); // youtube_id -> HTMLImageElement (focused-view neighbor preload)
const bookmarks = new Set(); // youtube_ids

let atlasImg = null;          // HTMLImageElement of /data/atlas.jpg
let atlasLoadStarted = false; // single-shot load latch

// Map view camera. zoom=1 → whole grid fits viewport; zoom=N → N× zoomed in.
// panX/panY are pixel offsets added on top of the fit-to-screen layout.
const MAP_ZOOM_MIN = 1.0;
const MAP_ZOOM_MAX = 60.0;
let mapView = { zoom: 1.0, panX: 0, panY: 0 };

function resetMapView() {
  mapView = { zoom: 1.0, panX: 0, panY: 0 };
}

function applyZoom(newZoom) {
  newZoom = Math.max(MAP_ZOOM_MIN, Math.min(MAP_ZOOM_MAX, newZoom));
  const oldZoom = mapView.zoom;
  if (newZoom === oldZoom) return;
  // Anchor zoom at viewport center: keep world point under center stable.
  const ratio = newZoom / oldZoom;
  mapView.panX *= ratio;
  mapView.panY *= ratio;
  mapView.zoom = newZoom;
}

function centerOnCursor() {
  // Pan so the focused cell sits at the viewport center, at current zoom.
  const canvas = els.map;
  const cssW = canvas.clientWidth;
  const cssH = canvas.clientHeight;
  const [H, W] = som.grid;
  const margin = 16;
  const fitSize = Math.min((cssW - margin * 2) / W,
                           (cssH - margin * 2) / H);
  const cellSize = fitSize * mapView.zoom;
  mapView.panX = (W / 2 - pos.x - 0.5) * cellSize;
  mapView.panY = (H / 2 - pos.y - 0.5) * cellSize;
}

let player = null;
let playerReady = false;
let userInteracted = false;
let isPlaying = false;

// ---------- init ----------

(async function init() {
  const resp = await fetch(SOM_URL);
  if (!resp.ok) {
    showError(`failed to load ${SOM_URL} (${resp.status})`);
    return;
  }
  som = await resp.json();
  cellByXY = new Map(som.cells.map(c => [`${c.x},${c.y}`, c]));
  await loadBookmarks();
  pos = loadPos() ?? firstFilledCell();
  renderFocused();
  bindGestures();
  fadeHintAfter(4000);
  loadYouTubeAPI();
})();

async function loadBookmarks() {
  try {
    const r = await fetch(BOOKMARKS_URL);
    if (!r.ok) return;
    const data = await r.json();
    for (const id of data.ids || []) bookmarks.add(id);
  } catch (_) { /* bookmarks are optional */ }
}

// ---------- search ----------

let textEmb = null;       // { data: Float32Array, ids: string[], n, dim }
let extractor = null;     // lazily-loaded MiniLM pipeline
let extractorLoading = null;
let cellByYouTubeId = null;

function buildCellIndex() {
  if (cellByYouTubeId) return cellByYouTubeId;
  cellByYouTubeId = new Map();
  for (const c of som.cells) {
    if (c.youtube_id) cellByYouTubeId.set(c.youtube_id, c);
  }
  return cellByYouTubeId;
}

async function ensureTextEmbeddings() {
  if (textEmb) return textEmb;
  setSearchStatus("loading index…");
  const [meta, buf] = await Promise.all([
    fetch(TEXT_META_URL).then(r => r.json()),
    fetch(TEXT_BIN_URL).then(r => r.arrayBuffer()),
  ]);
  textEmb = {
    data: new Float32Array(buf),
    ids: meta.ids,
    n: meta.n,
    dim: meta.dim,
  };
  return textEmb;
}

async function ensureExtractor() {
  if (extractor) return extractor;
  if (extractorLoading) return extractorLoading;
  setSearchStatus("loading model (~25 MB, one-time)…");
  extractorLoading = (async () => {
    const mod = await import(/* @vite-ignore */ TRANSFORMERS_ESM);
    extractor = await mod.pipeline(
      "feature-extraction",
      "Xenova/all-MiniLM-L6-v2",
      { quantized: true },
    );
    return extractor;
  })();
  await extractorLoading;
  extractorLoading = null;
  return extractor;
}

async function runSearch(query) {
  query = query.trim();
  if (!query) return;
  try {
    const [te, ext] = await Promise.all([
      ensureTextEmbeddings(),
      ensureExtractor(),
    ]);
    setSearchStatus("encoding query…");
    const out = await ext(query, { pooling: "mean", normalize: true });
    const q = out.data; // typed array, length = dim
    let bestI = -1;
    let bestS = -Infinity;
    for (let i = 0; i < te.n; i++) {
      let s = 0;
      const off = i * te.dim;
      for (let j = 0; j < te.dim; j++) s += te.data[off + j] * q[j];
      if (s > bestS) { bestS = s; bestI = i; }
    }
    if (bestI < 0) {
      setSearchStatus("no match");
      return;
    }
    const cells = buildCellIndex();
    const cell = cells.get(te.ids[bestI]);
    if (!cell) {
      setSearchStatus("match has no cell");
      return;
    }
    pos = { x: cell.x, y: cell.y };
    savePos();
    if (mode !== "focused") showFocused();
    else renderFocused();
    setSearchStatus(`→ ${cell.title.slice(0, 60)} (sim ${bestS.toFixed(2)})`);
    closeSearchSoon();
  } catch (e) {
    console.error(e);
    setSearchStatus("search failed (see console)");
  }
}

function setSearchStatus(s) { els.searchSt.textContent = s; }

function openSearch() {
  els.searchOv.classList.remove("hidden");
  els.searchTgl.style.opacity = "0";
  setSearchStatus("");
  // Defer focus so the click that opened it doesn't get blamed.
  setTimeout(() => els.searchIn.focus(), 50);
}

function closeSearch() {
  els.searchOv.classList.add("hidden");
  els.searchTgl.style.opacity = "";
  els.searchIn.blur();
}

function closeSearchSoon() { setTimeout(closeSearch, 1100); }

// ---------- state ----------

function thumbUrl(youtubeId) {
  return `https://i.ytimg.com/vi/${youtubeId}/hqdefault.jpg`;
}

function cellAt(x, y) { return cellByXY.get(`${x},${y}`); }

function firstFilledCell() {
  const filled = som.cells.find(c => c.youtube_id);
  return filled ? { x: filled.x, y: filled.y } : { x: 0, y: 0 };
}

function loadPos() {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return null;
    const p = JSON.parse(raw);
    if (cellAt(p.x, p.y)?.youtube_id) return p;
  } catch (_) {}
  return null;
}

function savePos() {
  try { localStorage.setItem(LS_KEY, JSON.stringify(pos)); } catch (_) {}
}

// ---------- focused cell ----------

function renderFocused() {
  const cell = cellAt(pos.x, pos.y);
  const [H, W] = som.grid;
  if (cell && cell.youtube_id) {
    els.thumb.src = thumbUrl(cell.youtube_id);
    els.title.textContent = cell.title || "";
    els.tags.textContent = (cell.tags || []).slice(0, 6).join(" · ");
    playerLoad(cell.youtube_id);
    els.bookmark.classList.toggle("hidden", !bookmarks.has(cell.youtube_id));
  } else {
    els.thumb.removeAttribute("src");
    els.title.textContent = "(empty cell)";
    els.tags.textContent = "";
    els.bookmark.classList.add("hidden");
  }
  els.pos.textContent = `(${pos.x}, ${pos.y}) of ${W}×${H}`;
  preloadNeighbors();
}

function preloadNeighbors() {
  for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1]]) {
    const n = cellAt(pos.x + dx, pos.y + dy);
    if (n && n.youtube_id && !imgCache.has(n.youtube_id)) {
      const img = new Image();
      img.src = thumbUrl(n.youtube_id);
      imgCache.set(n.youtube_id, img);
    }
  }
}

function move(dx, dy) {
  const [H, W] = som.grid;
  const nx = Math.max(0, Math.min(W - 1, pos.x + dx));
  const ny = Math.max(0, Math.min(H - 1, pos.y + dy));
  if (nx === pos.x && ny === pos.y) return;
  pos = { x: nx, y: ny };
  savePos();
  if (mode === "map") drawMap();
  else renderFocused();
}

// ---------- YouTube IFrame player ----------

function loadYouTubeAPI() {
  // YT API calls this global when its script finishes loading.
  window.onYouTubeIframeAPIReady = onAPIReady;
  const s = document.createElement("script");
  s.src = "https://www.youtube.com/iframe_api";
  document.head.appendChild(s);
}

function onAPIReady() {
  const cell = cellAt(pos.x, pos.y);
  if (!cell?.youtube_id) return;
  player = new YT.Player("player", {
    videoId: cell.youtube_id,
    playerVars: {
      autoplay: 1,
      controls: 0,
      mute: 1,
      playsinline: 1,
      modestbranding: 1,
      rel: 0,
      disablekb: 1,
      iv_load_policy: 3,
    },
    events: {
      onReady: () => {
        playerReady = true;
        els.playerWrap.classList.add("ready");
        // pos may have moved between API-load and ready; sync now.
        const current = cellAt(pos.x, pos.y);
        if (current?.youtube_id && current.youtube_id !== cell.youtube_id) {
          player.loadVideoById(current.youtube_id);
        }
      },
      onStateChange: e => {
        isPlaying = e.data === YT.PlayerState.PLAYING;
      },
    },
  });
}

function playerLoad(youtubeId) {
  if (!playerReady) return;
  try { player.loadVideoById(youtubeId); } catch (_) {}
}

// ---------- map view ----------

function showMap() {
  if (mode === "map") return;
  mode = "map";
  els.focused.classList.add("hidden");
  els.map.classList.remove("hidden");
  if (playerReady) try { player.pauseVideo(); } catch (_) {}
  blurActive();
  resetMapView();
  drawMap();
}

function showFocused() {
  if (mode === "focused") return;
  mode = "focused";
  els.map.classList.add("hidden");
  els.focused.classList.remove("hidden");
  renderFocused();
  if (playerReady) try { player.playVideo(); } catch (_) {}
  blurActive();
}

function blurActive() {
  // The YouTube iframe captures keyboard focus when playback starts;
  // arrow keys would then go to YT's window, not ours. Kick focus back
  // to body so our window keydown listener fires.
  const a = document.activeElement;
  if (a && a !== document.body && typeof a.blur === "function") a.blur();
}

function ensureAtlas() {
  if (atlasImg || atlasLoadStarted) return;
  atlasLoadStarted = true;
  const img = new Image();
  img.onload = () => {
    atlasImg = img;
    if (mode === "map") drawMap();
  };
  img.onerror = () => {
    // Atlas missing — map view falls back to the dark grid, which is fine.
    console.warn("atlas.jpg failed to load; map view will show a blank grid");
  };
  img.src = ATLAS_URL;
}

function drawMap() {
  const canvas = els.map;
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth;
  const cssH = canvas.clientHeight;
  canvas.width = cssW * dpr;
  canvas.height = cssH * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, cssW, cssH);

  const [H, W] = som.grid;
  const margin = 16;
  const fitSize = Math.min((cssW - margin * 2) / W,
                           (cssH - margin * 2) / H);
  const cellSize = fitSize * mapView.zoom;
  const gridPxW = cellSize * W;
  const gridPxH = cellSize * H;
  // Center the grid, then translate by pan.
  const ox = (cssW - gridPxW) / 2 + mapView.panX;
  const oy = (cssH - gridPxH) / 2 + mapView.panY;

  ctx.fillStyle = "#111";
  ctx.fillRect(ox, oy, gridPxW, gridPxH);

  // Single atlas draw replaces 10k drawImage calls.
  if (atlasImg) {
    ctx.drawImage(atlasImg, ox, oy, gridPxW, gridPxH);
  } else {
    ensureAtlas();
  }

  // Bookmark highlights on the map.
  if (bookmarks.size > 0) {
    ctx.strokeStyle = "#ffd24a";
    ctx.lineWidth = Math.max(2, Math.floor(cellSize / 12));
    for (const c of som.cells) {
      if (c.youtube_id && bookmarks.has(c.youtube_id)) {
        ctx.strokeRect(ox + c.x * cellSize + 1,
                       oy + c.y * cellSize + 1,
                       cellSize - 2, cellSize - 2);
      }
    }
  }

  // Current-cell cursor (drawn last so it's on top of bookmark rings).
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 2;
  ctx.strokeRect(ox + pos.x * cellSize + 1,
                 oy + pos.y * cellSize + 1,
                 cellSize - 2, cellSize - 2);

  canvas._geom = { ox, oy, cellSize };
}

function mapTap(clientX, clientY) {
  const g = els.map._geom;
  if (!g) return;
  const rect = els.map.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  const cx = Math.floor((x - g.ox) / g.cellSize);
  const cy = Math.floor((y - g.oy) / g.cellSize);
  const [H, W] = som.grid;
  if (cx < 0 || cx >= W || cy < 0 || cy >= H) return;
  const cell = cellAt(cx, cy);
  if (!cell || !cell.youtube_id) return;
  pos = { x: cx, y: cy };
  savePos();
  showFocused();
}

// ---------- gestures ----------

function notifyUserInteraction() {
  if (userInteracted) return;
  userInteracted = true;
  els.audioHint.classList.add("hidden");
  if (playerReady) try { player.unMute(); } catch (_) {}
}

function togglePlayPause() {
  if (!playerReady) return;
  try {
    if (isPlaying) player.pauseVideo();
    else player.playVideo();
  } catch (_) {}
}

function toggleMute() {
  if (!playerReady) return;
  try {
    if (player.isMuted()) {
      player.unMute();
      userInteracted = true;
      els.audioHint.classList.add("hidden");
    } else {
      player.mute();
    }
  } catch (_) {}
}

function bindGestures() {
  let touchStart = null;        // {x, y, t} for swipe/tap tracking
  let pinchStart = null;        // {dist, initialZoom} for pinch tracking
  let lastPan = null;           // last 1-finger pos, for map drag
  let movedSignificantly = false;

  els.root.addEventListener("touchstart", e => {
    notifyUserInteraction();
    if (e.touches.length === 2) {
      pinchStart = {
        dist: touchDist(e.touches[0], e.touches[1]),
        initialZoom: mapView.zoom,
      };
      touchStart = null;
      lastPan = null;
    } else if (e.touches.length === 1) {
      const t = e.touches[0];
      touchStart = { x: t.clientX, y: t.clientY, t: Date.now() };
      lastPan = { x: t.clientX, y: t.clientY };
      movedSignificantly = false;
    }
  }, { passive: true });

  els.root.addEventListener("touchmove", e => {
    if (e.touches.length === 2 && pinchStart) {
      const d = touchDist(e.touches[0], e.touches[1]);
      if (mode === "map") {
        // Continuous zoom around viewport center.
        const newZoom = pinchStart.initialZoom * (d / pinchStart.dist);
        applyZoom(newZoom);
        drawMap();
      } else {
        // Focused mode: pinch fingers together past threshold → open map.
        const delta = d - pinchStart.dist;
        if (delta < -PINCH_THRESHOLD) {
          showMap();
          pinchStart = null;
        }
      }
    } else if (e.touches.length === 1 && touchStart && lastPan) {
      const t = e.touches[0];
      const dx = t.clientX - touchStart.x;
      const dy = t.clientY - touchStart.y;
      if (Math.hypot(dx, dy) > TAP_MAX_MOVE) movedSignificantly = true;
      if (mode === "map" && movedSignificantly) {
        const stepX = t.clientX - lastPan.x;
        const stepY = t.clientY - lastPan.y;
        mapView.panX += stepX;
        mapView.panY += stepY;
        lastPan = { x: t.clientX, y: t.clientY };
        drawMap();
      }
    }
  }, { passive: true });

  els.root.addEventListener("touchend", e => {
    if (touchStart && e.changedTouches.length === 1) {
      const t = e.changedTouches[0];
      const dx = t.clientX - touchStart.x;
      const dy = t.clientY - touchStart.y;
      const dt = Date.now() - touchStart.t;
      const dist = Math.hypot(dx, dy);

      if (dist >= SWIPE_THRESHOLD && mode === "focused") {
        if (Math.abs(dx) > Math.abs(dy)) move(dx > 0 ? -1 : 1, 0);
        else                              move(0, dy > 0 ? -1 : 1);
      } else if (!movedSignificantly && dt < TAP_MAX_TIME) {
        // It's a tap.
        if (mode === "map") {
          mapTap(t.clientX, t.clientY);
        } else {
          togglePlayPause();
        }
      }
      // Drag in map mode is "pan only" — no other side effect on release.
    }
    touchStart = null;
    pinchStart = null;
    lastPan = null;
  }, { passive: true });

  // Search bar bindings.
  els.searchTgl.addEventListener("click", e => {
    e.stopPropagation();
    openSearch();
  });
  els.searchIn.addEventListener("keydown", e => {
    if (e.key === "Enter") runSearch(els.searchIn.value);
    else if (e.key === "Escape") closeSearch();
  });
  // Tap outside the input closes the overlay.
  document.addEventListener("touchstart", e => {
    if (!els.searchOv.classList.contains("hidden")) {
      if (!els.searchOv.contains(e.target) && e.target !== els.searchTgl) {
        closeSearch();
      }
    }
  }, { passive: true, capture: true });

  // Tap the help overlay anywhere to close it.
  els.helpOv.addEventListener("click", () => els.helpOv.classList.add("hidden"));

  // Keyboard fallback for desktop testing.
  window.addEventListener("keydown", e => {
    if (e.key === "?" || (e.key === "/" && e.shiftKey)) {
      els.helpOv.classList.toggle("hidden");
      e.preventDefault();
      return;
    }
    if (e.key === "Escape" && !els.helpOv.classList.contains("hidden")) {
      els.helpOv.classList.add("hidden");
      return;
    }
    if (e.key === "/" && document.activeElement !== els.searchIn) {
      e.preventDefault();
      openSearch();
      return;
    }
    if (e.key === "Escape" && !els.searchOv.classList.contains("hidden")) {
      closeSearch();
      return;
    }
    if (document.activeElement === els.searchIn) return;
    if (e.key === "g") {
      if (mode === "focused") showMap();
      else                    showFocused();
      return;
    }
    // Zoom + recenter shortcuts (map view only).
    if (mode === "map") {
      if (e.key === "+" || e.key === "=") { applyZoom(mapView.zoom * 1.25); drawMap(); return; }
      if (e.key === "-" || e.key === "_") { applyZoom(mapView.zoom / 1.25); drawMap(); return; }
      if (e.key === "0")                  { resetMapView(); drawMap(); return; }
      if (e.key === "c")                  { centerOnCursor(); drawMap(); return; }
    }
    if (e.key === "Escape" && mode === "map") { showFocused(); return; }
    if (e.key === "m") { toggleMute(); return; }
    // Arrows work in both modes — focused moves the player, map moves the cursor.
    if (e.key === "ArrowLeft")  { move(-1, 0); e.preventDefault(); return; }
    if (e.key === "ArrowRight") { move( 1, 0); e.preventDefault(); return; }
    if (e.key === "ArrowUp")    { move(0, -1); e.preventDefault(); return; }
    if (e.key === "ArrowDown")  { move(0,  1); e.preventDefault(); return; }
    if (mode !== "focused") return;
    if (e.key === " ")          { togglePlayPause(); e.preventDefault(); }
    if (e.key === "u")          notifyUserInteraction();
  });

  window.addEventListener("resize", () => {
    if (mode === "map") drawMap();
  });
}

function touchDist(a, b) {
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
}

// ---------- misc ----------

function fadeHintAfter(ms) {
  setTimeout(() => els.hint.classList.add("fade"), ms);
}

function showError(msg) {
  document.body.innerHTML =
    `<div style="padding:20px;color:#f88;font-family:monospace;">${msg}</div>`;
}
