# -*- coding: utf-8 -*-
"""Rebuild the HTML map file cleanly from v6 (alt, Kassel) + v7 (main, Kreuz Wünnenberg) data."""
import io, json, math

import os
TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)))  # data files live next to this script
OUT = r'C:\Users\1977\Downloads\WP_Voehl_Route_Zeichen.html'
v6 = json.load(open(TMP + r'\final_route_v6.json', encoding='utf-8'))
v7 = json.load(open(TMP + r'\final_route_v7_main.json', encoding='utf-8'))

def hav(lat1, lon1, lat2, lon2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))

def dist_to_geom(lat, lon, geom):
    best = 1e9
    for lon2, lat2 in geom:
        if abs(lat2 - lat) > 0.005 or abs(lon2 - lon) > 0.008:
            continue
        d = hav(lat, lon, lat2, lon2)
        if d < best:
            best = d
    return best

res = json.load(open(TMP + r'\corridor_result_v6b.json', encoding='utf-8'))
corridor = [{'lat': n['lat'], 'lon': n['lon'], 'dist': n['dist_true']} for n in res]
# corridor split per route: dist measured against each geometry
corridor_alt = []
corridor_main = []
for c in corridor:
    d_alt = dist_to_geom(c['lat'], c['lon'], v6['geom'])
    d_main = dist_to_geom(c['lat'], c['lon'], v7['geom'])
    if d_alt <= 60:
        corridor_alt.append({'lat': c['lat'], 'lon': c['lon'], 'dist': round(d_alt)})
    if d_main <= 60:
        corridor_main.append({'lat': c['lat'], 'lon': c['lon'], 'dist': round(d_main)})

# Sign points (same as build_final.py)
D = json.load(open(TMP + r'\final_map_data.json', encoding='utf-8'))
berndorf = sorted(
    [n for n in D['b252_giveway_wide'] if 51.303 <= n['lat'] <= 51.317 and 8.893 <= n['lon'] <= 8.917],
    key=lambda n: n['lat'])
SIGNS = [{'lat': 51.248770, 'lon': 8.968520, 'n': 1,
          'title': 'Alraft — Wegweiser (Bild 05/05a/05b)',
          'desc': 'Перекрёсток L3084→B251, An der Keßladerseite. Указатель «Vöhl 7 km / Alraft 1 km», высота ок. 1,24 м — демонтировать, после проезда установить обратно.'}]
for i, n in enumerate(berndorf, start=2):
    SIGNS.append({'lat': n['lat'], 'lon': n['lon'], 'n': i,
                  'title': 'Berndorf, B252 — знак приоритета (Bild 08–08c)',
                  'desc': 'Знак Zeichen 222 (Vorfahrt gewähren) на островке/примыкании ул. к B252. Демонтировать перед проездом, установить после.'})

geojson = json.dumps({'type': 'LineString', 'coordinates': v6['geom']})
geojson_main = json.dumps({'type': 'LineString', 'coordinates': v7['geom']})
signs_js = json.dumps(SIGNS, ensure_ascii=False)
corridor_js = json.dumps(corridor_alt, ensure_ascii=False)
corridor_main_js = json.dumps(corridor_main, ensure_ascii=False)

km_alt = str(round(v6['distance_m']/1000, 1)).replace('.', ',')
km_main = str(round(v7['distance_m']/1000, 1)).replace('.', ',')

html = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#0d3d78"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><meta name="apple-mobile-web-app-title" content="Transport"><link rel="apple-touch-icon" href="/icon-192.png">
<title>WP Vöhl — Rückführung GENO: маршруты (осн. + альт.) и точки снятия знаков</title>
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
  .sign-icon{{background:#c62828;color:#fff;border:2px solid #fff;border-radius:50%;font:bold 12px/20px Segoe UI,Arial;
    text-align:center;width:22px;height:22px;box-shadow:0 1px 4px rgba(0,0,0,.5)}}
  .corr-icon{{background:#fbc02d;color:#333;border:2px solid #fff;border-radius:50%;font:bold 10px/14px Segoe UI,Arial;
    text-align:center;width:18px;height:18px;box-shadow:0 1px 4px rgba(0,0,0,.55);box-sizing:border-box}}
  .start-icon,.end-icon{{background:#1565c0;color:#fff;border:2px solid #fff;border-radius:50%;font:bold 11px/20px Segoe UI,Arial;
    text-align:center;width:22px;height:22px;box-shadow:0 1px 4px rgba(0,0,0,.5)}}
  @keyframes mePulse{{0%{{transform:scale(.6);opacity:.9}}70%{{transform:scale(1.6);opacity:0}}100%{{transform:scale(1.6);opacity:0}}}}
  .leaflet-top.leaflet-right .leaflet-control-layers{{margin-top:46px}}
  @media (max-width: 640px) {{
    .panel{{top:64px;right:8px;left:auto;max-width:46vw;max-height:46vh;overflow-y:auto;padding:7px 10px;font-size:11px;line-height:1.4;
      transform:translateX(calc(100% + 20px))}}
    .panel.open{{transform:none}}
    .panel-tab{{top:64px;padding:12px 8px}}
    .panel b{{font-size:12px}}
    .leaflet-top.leaflet-right .leaflet-control-layers{{margin-top:0}}
    .leaflet-control-layers{{max-width:46vw;font-size:12px}}
    .leaflet-control-layers.expanded{{max-height:60vh;overflow-y:auto}}
    .leaflet-control-zoom a{{width:34px !important;height:34px !important;line-height:32px !important;font-size:18px}}
    #geoBtn,#blinkBtn,#centerBtn{{padding:12px 14px !important;font-size:13px !important}}
  }}
</style>
</head>
<body>
<button class="panel-tab" id="panelTab" title="Легенда">ℹ️</button>
<div class="panel" id="legendPanel">
  <b>Windpark Vöhl → A44 AS Diemelstadt</b><br>
  Rückführung «GENO geteilt» (E-160 EP5)<br>
  Основной: <b>{km_main} км</b> — B252, направо на AS(63), A44 → Kreuz Wünnenberg<br>
  Альтернатива: <b>{km_alt} км</b> — B252, налево на AS(63), A44 → Kassel (разд. 2.3)<br>
  🔴 1–13: точки снятия/возврата знаков (по документу, общие для обоих)<br>
  ⚠ жёлтые: возможные помехи — знаки у примыканий (свой набор для каждого маршрута)<br>
  🔵 A — старт (Windpark), B/C — финиш (A44 зап./вост.)<br>
  Слои маршрутов переключаются в контроле слоёв (справа сверху)<br>
  <span style="color:#666">Источники: SETREO VS 1 (31.07.2026), OSM</span>
</div>
<div id="map"></div>
<script>
const routeAlt = {geojson};
const routeMain = {geojson_main};
const signs = {signs_js};
const corridorAlt = {corridor_js};
const corridorMain = {corridor_main_js};
const altPts = routeAlt.coordinates.map(c => [c[1], c[0]]);
const mainPts = routeMain.coordinates.map(c => [c[1], c[0]]);
const allPts = altPts.concat(mainPts);
const map = window.map = L.map('map');
map.fitBounds(L.latLngBounds(allPts).pad(0.03));
const osmLayer = L.tileLayer('https://tile.openstreetmap.de/{{z}}/{{x}}/{{y}}.png', {{
  maxZoom: 18, attribution: '© OpenStreetMap (openstreetmap.de)'
}}).addTo(map);
const satLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom: 18, attribution: '© Esri World Imagery'}});
const satLabels = L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom: 19, opacity: 1}});
const satTransport = L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{{z}}/{{y}}/{{x}}', {{maxZoom:19, opacity:1}});
satLayer.on('add', () => {{ satLabels.addTo(map).bringToFront(); satTransport.addTo(map).bringToFront(); }});
satLayer.on('remove', () => {{ map.removeLayer(satLabels); map.removeLayer(satTransport); }});

// ---- route layers (toggleable) ----
const mainGroup = L.layerGroup();
const altGroup = L.layerGroup();
L.polyline(mainPts, {{color:'#0d3d78', weight:9, opacity:.25}}).addTo(mainGroup);
const mainLine = L.polyline(mainPts, {{color:'#1565c0', weight:5, opacity:.9}}).addTo(mainGroup);
L.polyline(altPts, {{color:'#0d3d78', weight:9, opacity:.25}}).addTo(altGroup);
const altLine = L.polyline(altPts, {{color:'#6a1b9a', weight:5, opacity:.9, dashArray:'8 6'}}).addTo(altGroup);
// dashed tails: A (turbine) -> line start; line end -> B/C
L.polyline([[51.214878, 8.968903], altPts[0]], {{color:'#1565c0', weight:3, dashArray:'6 6', opacity:.8}}).addTo(map);
L.polyline([altPts[altPts.length-1], [51.4899, 9.01073]], {{color:'#6a1b9a', weight:3, dashArray:'6 6', opacity:.8}}).addTo(altGroup);
L.polyline([mainPts[mainPts.length-1], [51.4880, 9.0600]], {{color:'#1565c0', weight:3, dashArray:'6 6', opacity:.8}}).addTo(mainGroup);
mainGroup.addTo(map); // main route ON by default

function corridorIcon(n) {{
  return L.divIcon({{className:'', iconSize:[18,18], iconAnchor:[9,9],
    html:'<div class="corr-icon">'+n+'</div>'}});
}}
// yellow corridor per route (toggled with its route)
const corrMainGroup = L.layerGroup();
corridorMain.forEach((c, i) => {{
  L.marker([c.lat, c.lon], {{icon: corridorIcon(i+1)}})
    .bindPopup('<b>⚠ Возможная помеха №'+(i+1)+' (осн. маршрут)</b><br>Знак приора/указатель у примыкания (~'+c.dist+' м от оси маршрута).<br>В документе SETREO НЕ помечен к снятию — проверить визуально.')
    .addTo(corrMainGroup);
}});
const corrAltGroup = L.layerGroup();
corridorAlt.forEach((c, i) => {{
  L.marker([c.lat, c.lon], {{icon: corridorIcon(i+1)}})
    .bindPopup('<b>⚠ Возможная помеха №'+(i+1)+' (альтернатива)</b><br>Знак приора/указатель у примыкания (~'+c.dist+' м от оси маршрута).<br>В документе SETREO НЕ помечен к снятию — проверить визуально.')
    .addTo(corrAltGroup);
}});
mainGroup.addTo(map); // main route ON by default
corrMainGroup.addTo(map);
L.control.layers({{
  'Схема (OSM)': osmLayer,
  'Спутник (Esri)': satLayer,
  'Основной (Kreuz Wünnenberg)': mainGroup,
  'Альтернатива (Kassel, разд. 2.3)': altGroup
}}, {{
  '⚠ Помехи осн. маршрута (жёлтые)': corrMainGroup,
  '⚠ Помехи альтернативы (жёлтые)': corrAltGroup
}}, {{collapsed: window.matchMedia('(max-width: 640px)').matches}}).addTo(map);
// sync corridor layers with route selection
map.on('overlayadd overlayremove', e => {{
  if (e.name === 'Основной (Kreuz Wünnenberg)') {{ if (map.hasLayer(mainGroup)) corrMainGroup.addTo(map); else corrMainGroup.remove(); }}
  if (e.name === 'Альтернатива (Kassel, разд. 2.3)') {{ if (map.hasLayer(altGroup)) corrAltGroup.addTo(map); else corrAltGroup.remove(); }}
}});
// red sign markers are common to both routes
signs.forEach(s => {{
  L.marker([s.lat, s.lon], {{
    icon: L.divIcon({{className:'', html:'<div class="sign-icon">'+s.n+'</div>', iconSize:[22,22], iconAnchor:[11,11]}})
  }}).addTo(map).bindPopup('<b>'+s.n+'. '+s.title+'</b><br>'+s.desc);
}});
L.marker([51.214878, 8.968903], {{
  icon: L.divIcon({{className:'', html:'<div class="start-icon">A</div>', iconSize:[22,22], iconAnchor:[11,11]}})
}}).addTo(map).bindPopup('<b>A — Windpark Vöhl (у турбины, Basdorf)</b><br>Старт, 51.21488, 8.96890');
L.marker([51.4899, 9.01073], {{
  icon: L.divIcon({{className:'', html:'<div class="end-icon">B</div>', iconSize:[22,22], iconAnchor:[11,11]}})
}}).addTo(map).bindPopup('<b>B — A44 AS(63) Diemelstadt, рампа Kassel</b><br>Финиш альтернативы (налево), 51.48990, 9.01073');
L.marker([51.4880, 9.0600], {{
  icon: L.divIcon({{className:'', html:'<div class="end-icon">C</div>', iconSize:[22,22], iconAnchor:[11,11]}})
}}).addTo(map).bindPopup('<b>C — A44 → Kreuz Wünnenberg</b><br>Финиш основного маршрута (направо), 51.48800, 9.06000');

// ---- live geolocation (starts on first user gesture, then continuous) ----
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
// blink toggle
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
  // keep the vehicle marker below sign/corridor markers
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
// re-center button: return map to live position and re-enable follow mode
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
// auto-start attempt: on many mobile browsers first touch anywhere triggers the permission prompt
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
print('HTML rebuilt: main', km_main, 'km /', len(v7['geom']), 'pts; alt', km_alt, 'km /', len(v6['geom']), 'pts;',
      len(corridor_main), 'corr main;', len(corridor_alt), 'corr alt;', len(SIGNS), 'signs')
