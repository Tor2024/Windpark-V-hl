# -*- coding: utf-8 -*-
"""Build ENW 07900 route map HTML: single route, 15 measure zones with sign-action popups."""
import io, json, re, os

TMP = os.path.dirname(os.path.abspath(__file__))
OUT = r'C:\Users\1977\Downloads\ENW_07900_Route_Massnahmen.html'

route = json.load(open(TMP + r'\enw_route_v1.json', encoding='utf-8'))
zones = json.load(open(TMP + r'\enw_zones.json', encoding='utf-8'))
corr = json.load(open(TMP + r'\enw_corr.json', encoding='utf-8'))

# ---- parse measures and assign to zones by page ----
rows = []
for line in io.open(TMP + r'\enw_measures.txt', encoding='utf-8'):
    m = re.match(r'p(\d+)\s+([\d\.\-]+[a-z]?)\.?\s*\|(.*?)\|(.*?)$', line.strip())
    if not m:
        continue
    page = int(m.group(1))
    mid = m.group(2).strip()
    actions_raw = m.group(4)
    acts = [a.strip(' ;,') for a in actions_raw.split(';')]
    acts = [a for a in acts if a and len(a) > 3]
    rows.append((page, mid, acts))

def zone_for_page(p):
    for z in zones:
        pr = z['pages']  # e.g. "p5–7" or "p20"
        nums = [int(x) for x in re.findall(r'\d+', pr)]
        lo, hi = (nums[0], nums[-1]) if len(nums) > 1 else (nums[0], nums[0])
        if lo <= p <= hi:
            return z['n']
    return None

zone_actions = {z['n']: [] for z in zones}
zone_ids = {z['n']: [] for z in zones}
for page, mid, acts in rows:
    zn = zone_for_page(page)
    if zn is None:
        continue
    zone_ids[zn].append(mid)
    for a in acts:
        a_clean = re.sub(r'\s+', ' ', a).strip(' ;,')
        if a_clean and a_clean not in zone_actions[zn]:
            zone_actions[zn].append(a_clean)

ZJS = []
for z in zones:
    ZJS.append({
        'lat': z['lat'], 'lon': z['lon'], 'n': z['n'],
        'title': z['title'], 'pages': z['pages'],
        'ids': zone_ids[z['n']],
        'actions': zone_actions[z['n']],
    })
zones_js = json.dumps(ZJS, ensure_ascii=False)
corr_js = json.dumps([{'lat': c['lat'], 'lon': c['lon'], 'n': c['n'], 'dist': c['dist_m'], 'ramp': c.get('ramp', False)} for c in corr], ensure_ascii=False)

geojson = json.dumps({'type': 'LineString', 'coordinates': route['geom']})
km = str(round(route['distance_m']/1000, 1)).replace('.', ',')
mins = str(round(route['duration_s']/60)).replace('.', ',')

html = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#0d3d78"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><meta name="apple-mobile-web-app-title" content="Transport"><link rel="apple-touch-icon" href="/icon-192.png">
<title>ENW 07900 — E175 RTB: маршрут 55 км и 15 зон мероприятий</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html,body,#map{{height:100%;margin:0}}
  .panel{{position:absolute;top:10px;right:10px;z-index:1000;background:#fff;padding:10px 14px;border-radius:8px;
    box-shadow:0 2px 8px rgba(0,0,0,.25);font:13px/1.5 Segoe UI,Arial;max-width:340px;
    transform:translateX(calc(100% + 20px));transition:transform .3s cubic-bezier(.22,1,.36,1)}}
  .panel.open{{transform:none}}
  .panel-tab{{position:absolute;top:10px;right:10px;z-index:1001;background:#fff;border:0;border-radius:8px 0 0 8px;
    padding:10px 8px;font:bold 16px/1 Segoe UI,Arial;box-shadow:0 2px 8px rgba(0,0,0,.25);cursor:pointer}}
  .panel b{{font-size:14px}}
  .zone-icon{{background:#e65100;color:#fff;border:2px solid #fff;border-radius:50%;font:bold 12px/20px Segoe UI,Arial;
    text-align:center;width:24px;height:24px;box-shadow:0 1px 4px rgba(0,0,0,.5)}}
  .corr-icon{{background:#fbc02d;color:#fff;border:2px solid #fff;border-radius:50%;font:bold 10px/16px Segoe UI,Arial;
    text-align:center;width:18px;height:18px;box-shadow:0 1px 4px rgba(0,0,0,.5)}}
  .start-icon,.end-icon{{background:#1565c0;color:#fff;border:2px solid #fff;border-radius:50%;font:bold 11px/20px Segoe UI,Arial;
    text-align:center;width:22px;height:22px;box-shadow:0 1px 4px rgba(0,0,0,.5)}}
  .panel-toggle{{display:none}}
  .leaflet-top.leaflet-right .leaflet-control-layers{{margin-top:46px}}
  @keyframes mePulse{{0%{{transform:scale(.6);opacity:.9}}70%{{transform:scale(1.6);opacity:0}}100%{{transform:scale(1.6);opacity:0}}}}
  @media (max-width: 640px) {{
    .panel{{top:64px;right:8px;left:auto;max-width:46vw;max-height:46vh;overflow-y:auto;padding:7px 10px;font-size:11px;line-height:1.4;
      transform:translateX(calc(100% + 20px))}}
    .panel.open{{transform:none}}
    .panel-tab{{top:64px;padding:12px 8px}}
    .panel b{{font-size:12px}}
    .leaflet-top.leaflet-right .leaflet-control-layers{{margin-top:0}}
    .leaflet-control-zoom a{{width:34px !important;height:34px !important;line-height:32px !important;font-size:18px}}
  }}
</style>
</head>
<body>
<button class="panel-tab" id="panelTab" title="Легенда">ℹ️</button>
<div class="panel" id="legendPanel">
  <b>ENW 07900_1 — Umfahrung E175 RTB</b><br>
  A3 AS(42) Limburg-Nord → B49 → K448 → L3109 → L299 → B54 → A45 AS(24) Haiger/Burbach<br>
  Маршрут: <b>{km} км</b> (~{mins} мин, по документу 55 км)<br>
  🟠 1–15: зоны мероприятий — в каждой всплывашке все действия по знакам<br>
  ⚠ 1–{len(corr)}: возможные помехи — знаки у примыканий (OSM, вне зон документа)<br>
  🔵 A — старт (A3 AS42), B — финиш (A45 AS24)<br>
  Альтернативных маршрутов в документе НЕТ (проверено по всему тексту, разд. 3)<br>
  <span style="color:#666">Источник: SETREO ENW 07900_1 VS 8 (20.05.2026), OSM</span>
</div>
<div id="map"></div>
<script>
const route = {geojson};
const zones = {zones_js};
const corr = {corr_js};
const routePts = route.coordinates.map(c => [c[1], c[0]]);
const map = window.map = L.map('map');
map.fitBounds(L.latLngBounds(routePts).pad(0.03));
const osmLayer = L.tileLayer('https://tile.openstreetmap.de/{{z}}/{{x}}/{{y}}.png', {{
  maxZoom: 18, attribution: '© OpenStreetMap (openstreetmap.de)'
}}).addTo(map);
const satLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom: 18, attribution: '© Esri World Imagery'}});
const satLabels = L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom: 19, opacity: 1}});
const satTransport = L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom:19, opacity:1}});
satLayer.on('add', () => {{ satLabels.addTo(map).bringToFront(); satTransport.addTo(map).bringToFront(); }});
satLayer.on('remove', () => {{ map.removeLayer(satLabels); map.removeLayer(satTransport); }});
L.polyline(routePts, {{color:'#0d3d78', weight:9, opacity:.25}}).addTo(map);
L.polyline(routePts, {{color:'#1565c0', weight:5, opacity:.9}}).addTo(map);

zones.forEach(z => {{
  let lat = z.lat, lon = z.lon;
  const acts = z.actions.map(a => '• ' + a).join('<br>');
  const ids = z.ids.length ? ' (п. ' + z.ids.join(', ') + ')' : '';
  L.marker([lat, lon], {{
    icon: L.divIcon({{className:'', html:'<div class="zone-icon">'+z.n+'</div>', iconSize:[24,24], iconAnchor:[12,12]}}),
    zIndexOffset: 1000
  }}).addTo(map).bindPopup('<b>'+z.n+'. '+z.title+'</b> <span style="color:#888">'+z.pages+'</span><br>'+ids+'<br>'+(acts || 'без действий по знакам'), {{maxWidth:280}});
}});

// ---- yellow corridor markers (OSM sign recon outside document zones) ----
const corrGroup = L.layerGroup();
corr.forEach(c => {{
  L.marker([c.lat, c.lon], {{
    icon: L.divIcon({{className:'', html:'<div class="corr-icon">'+c.n+'</div>', iconSize:[18,18], iconAnchor:[9,9]}}),
    zIndexOffset: -500
  }}).addTo(corrGroup).bindPopup('<b>⚠ Возможная помеха №'+c.n+'</b><br>Знак у примыкания (данные OSM)<br>~'+c.dist+' м от оси маршрута'+(c.ramp?'<br><b>На съезде/рампе</b> — рядом с зоной документа':'')+'<br><span style="color:#888">В документе НЕ помечен — проверить визуально</span>', {{maxWidth:260}});
}});
corrGroup.addTo(map);
L.control.layers({{'Схема (OSM)': osmLayer, 'Спутник (Esri)': satLayer}}, {{'⚠ Возможные помехи — знаки (жёлтые)': corrGroup}}, {{collapsed: window.matchMedia('(max-width: 640px)').matches}}).addTo(map);

L.marker([50.398092, 8.073919], {{
  icon: L.divIcon({{className:'', html:'<div class="start-icon">A</div>', iconSize:[22,22], iconAnchor:[11,11]}})
}}).addTo(map).bindPopup('<b>A — A3 AS(42) Limburg-Nord, Rifa Köln</b><br>Старт, 50.39809, 8.07392');
L.marker([50.765894, 8.151385], {{
  icon: L.divIcon({{className:'', html:'<div class="end-icon">B</div>', iconSize:[22,22], iconAnchor:[11,11]}})
}}).addTo(map).bindPopup('<b>B — A45 AS(24) Haiger/Burbach, Rifa Dortmund</b><br>Финиш, 50.76589, 8.15139');

// ---- live geolocation (same pattern as Windpark map) ----
const meIcon = (pulse, heading) => L.divIcon({{className:'', iconSize:[34,22], iconAnchor:[17,11],
  html:'<div style="width:34px;height:22px;transform:rotate(' + (heading == null ? -90 : heading - 90) + 'deg)"><svg viewBox="0 0 34 22" xmlns="http://www.w3.org/2000/svg">'
 +'<path d="M3 14 L7 7 L20 6 L27 9 L32 12 L32 16 L2 16 Z" fill="#fbc02d" stroke="#5d4037" stroke-width="1.2"/>'
 +'<path d="M27 4 L33 9 L27 14 Z" fill="#1565c0" stroke="#0d3d78" stroke-width=".8"/>'
 +'<rect x="8" y="8.5" width="7" height="4" rx="1" fill="#fff" opacity=".85"/>'
 +'<circle cx="9" cy="17" r="2.6" fill="#263238" stroke="#000" stroke-width=".5"/>'
 +'<circle cx="25" cy="17" r="2.6" fill="#263238" stroke="#000" stroke-width=".5"/>'
 +'<rect x="2" y="12.5" width="2.5" height="2" fill="#fff176"/></svg>'
 +(pulse ? '<div style="position:absolute;left:9px;top:-6px;width:16px;height:16px;border-radius:50%;border:2px solid #fbc02d;animation:mePulse 2s ease-out infinite"></div>' : '')
 +'</div>'}});
let meMarker = null, meCircle = null, geoStarted = false, followMode = false, programmatic = false;
let lastPos = null, lastHeading = null;
const blinkBtn = L.control({{position:'bottomleft'}});
blinkBtn.onAdd = function() {{
  const d = L.DomUtil.create('div');
  d.innerHTML = '<button id="blinkBtn" style="background:#fff;border:0;border-radius:8px;padding:8px 12px;font:bold 13px Segoe UI,Arial;box-shadow:0 2px 8px rgba(0,0,0,.3);cursor:pointer;margin-right:8px">💡 Маячок: ВКЛ</button>';
  L.DomEvent.disableClickPropagation(d);
  return d;
}};
blinkBtn.addTo(map);
let blinkOn = true, blinkTimer = null;
function setBlink(on) {{
  blinkOn = on;
  document.getElementById('blinkBtn').textContent = on ? '💡 Маячок: ВКЛ' : '💡 Маячок: ВЫКЛ';
  if (blinkTimer) {{ clearInterval(blinkTimer); blinkTimer = null; }}
  if (on && meMarker) {{
    let phase = true;
    blinkTimer = setInterval(() => {{
      phase = !phase;
      meMarker.setIcon(meIcon(phase, lastHeading));
    }}, 1000);
  }}
}}
const followBtn = L.control({{position:'bottomleft'}});
followBtn.onAdd = function() {{
  const d = L.DomUtil.create('div');
  d.innerHTML = '<button id="geoBtn" style="background:#fff;border:0;border-radius:8px;padding:10px 16px;font:bold 14px Segoe UI,Arial;box-shadow:0 2px 8px rgba(0,0,0,.3);cursor:pointer">📍 Показать меня</button>';
  L.DomEvent.disableClickPropagation(d);
  return d;
}};
followBtn.addTo(map);
let wakeLock = null;
async function requestWakeLock() {{
  try {{
    if ('wakeLock' in navigator) {{
      wakeLock = await navigator.wakeLock.request('screen');
      wakeLock.addEventListener('release', () => {{ wakeLock = null; }});
    }}
  }} catch (err) {{ /* denied or unsupported — silently ignore */ }}
}}
async function reAcquireWakeLock() {{
  if ('wakeLock' in navigator && wakeLock === null) await requestWakeLock();
}}
document.addEventListener('visibilitychange', () => {{
  if (document.visibilityState === 'visible') reAcquireWakeLock();
}});
function startGeo() {{
  if (geoStarted) return; geoStarted = true;
  if (!navigator.geolocation) {{ alert('Геолокация не поддерживается этим браузером'); return; }}
  document.getElementById('geoBtn').textContent = '⏳ Запрос разрешения…';
  requestWakeLock();  // keep the screen on while tracking (iOS 16.4+ Safari)
  navigator.geolocation.watchPosition(onPos, onErr, {{enableHighAccuracy:true, maximumAge:2000, timeout:15000}});
}}
function onPos(p) {{
  const ll = [p.coords.latitude, p.coords.longitude];
  document.getElementById('geoBtn').textContent = '🎯 Слежение активно';
  // heading: prefer GPS course; fall back to bearing between fixes
  let heading = lastHeading;
  if (p.coords.heading != null && !isNaN(p.coords.heading)) {{
    heading = p.coords.heading;
  }} else if (lastPos && (p.coords.latitude !== lastPos[0] || p.coords.longitude !== lastPos[1])) {{
    const toRad = d => d * Math.PI / 180, toDeg = r => r * 180 / Math.PI;
    const dLon = toRad(p.coords.longitude - lastPos[1]);
    const la1 = toRad(lastPos[0]), la2 = toRad(p.coords.latitude);
    const y = Math.sin(dLon) * Math.cos(la2);
    const x = Math.cos(la1) * Math.sin(la2) - Math.sin(la1) * Math.cos(la2) * Math.cos(dLon);
    const brg = toDeg(Math.atan2(y, x));
    if (isFinite(brg)) heading = brg;
  }}
  if (heading != null) lastHeading = heading;
  lastPos = ll;
  if (!meMarker) {{
    meMarker = L.marker(ll, {{icon: meIcon(true, heading), zIndexOffset: -900}}).addTo(map)
      .bindPopup('<b>Вы здесь</b><br>Точность: ' + Math.round(p.coords.accuracy) + ' м');
    meCircle = L.circle(ll, {{radius: p.coords.accuracy, color:'#fbc02d', weight:1, fillOpacity:.08, interactive:false}}).addTo(map);
    meMarker.on('click', () => meMarker.openPopup());
    programmatic = true;
    map.setView(ll, 16);
    setTimeout(() => {{ programmatic = false; }}, 800);
    followMode = true;
    map.on('dragstart zoomstart', () => {{
      if (programmatic) return;
      followMode = false;
      if (meMarker) document.getElementById('centerBtn').style.display = 'inline-block';
    }});
    setBlink(true);
  }} else {{
    meMarker.setLatLng(ll);
    meCircle.setLatLng(ll).setRadius(p.coords.accuracy);
    meMarker.getPopup().setContent('<b>Вы здесь</b><br>Точность: ' + Math.round(p.coords.accuracy) + ' м');
    meMarker.setIcon(meIcon(blinkOn, heading));  // rotate to course
  }}
  if (meMarker.getElement()) meMarker.getElement().style.zIndex = 300;
  if (followMode) map.setView(ll, map.getZoom());
}}
function onErr(e) {{
  document.getElementById('geoBtn').textContent = '📍 Показать меня';
  geoStarted = false;
  if (e.code === 1) alert('Доступ к геолокации запрещён. Разрешите его в настройках сайта (иконка замка в адресной строке).');
  else if (e.code === 3) alert('Не удалось получить координаты. Проверьте, включён ли GPS.');
}}
document.getElementById('geoBtn').addEventListener('click', startGeo);
document.getElementById('blinkBtn').addEventListener('click', () => setBlink(!blinkOn));
const centerBtn = L.control({{position:'bottomleft'}});
centerBtn.onAdd = function() {{
  const d = L.DomUtil.create('div');
  d.innerHTML = '<button id="centerBtn" style="background:#fff;border:0;border-radius:8px;padding:8px 12px;font:bold 13px Segoe UI,Arial;box-shadow:0 2px 8px rgba(0,0,0,.3);cursor:pointer;display:none">🎯 К машине</button>';
  L.DomEvent.disableClickPropagation(d);
  return d;
}};
centerBtn.addTo(map);
map.on('dragstart', () => {{ if (meMarker) document.getElementById('centerBtn').style.display = 'inline-block'; }});
document.getElementById('centerBtn').addEventListener('click', () => {{
  if (!meMarker) return;
  programmatic = true;
  map.setView(meMarker.getLatLng(), Math.max(map.getZoom(), 16));
  setTimeout(() => {{ programmatic = false; }}, 800);
  followMode = true;
  document.getElementById('centerBtn').style.display = 'none';
}});
map.once('click', startGeo);
// legend panel: hidden off-screen right, opens via tab button; closed by default on mobile
const legendPanel = document.getElementById('legendPanel');
const panelTab = document.getElementById('panelTab');
function setPanel(open) {{
  legendPanel.classList.toggle('open', open);
  panelTab.textContent = open ? '✖' : 'ℹ️';
  panelTab.title = open ? 'Скрыть легенду' : 'Легенда';
}}
panelTab.addEventListener('click', () => setPanel(!legendPanel.classList.contains('open')));
setPanel(!window.matchMedia('(max-width: 640px)').matches);
</script>
</body>
</html>'''

io.open(OUT, 'w', encoding='utf-8').write(html)
print('ENW HTML rebuilt:', km, 'km /', len(route['geom']), 'pts;', len(ZJS), 'zones;',
      sum(len(z['actions']) for z in ZJS), 'unique actions')
for z in ZJS:
    print(f"  z{z['n']} {z['title']}: {len(z['ids'])} measures, {len(z['actions'])} actions")
