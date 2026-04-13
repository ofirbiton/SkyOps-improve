// MapExporter.js
// Produces orthophoto + streets/buildings images by fetching publicly accessible,
// CORS-enabled Esri tile services and stitching them into a canvas.
//
// WHY this works while html2canvas / canvas.toDataURL() didn't:
//   GovMap's satellite tiles are cross-origin and the browser marks the WebGL
//   canvas as "tainted" — toDataURL() throws SecurityError.
//   Here we instead:
//     1. fetch() each standard tile → res.blob()
//     2. URL.createObjectURL(blob) → a blob: URI (treated as same-origin)
//     3. drawImage() with the blob URI → canvas stays UN-tainted
//     4. canvas.toDataURL() works reliably every time.
//
// Tile sources (both CORS-enabled, no API key required):
//   Satellite  – Esri World Imagery
//   Streets    – Esri World Street Map

import proj4 from 'proj4';

// ── Projection definitions ────────────────────────────────────────────────────
const ITM =
  '+proj=tmerc +lat_0=31.73439361111111 +lon_0=35.20451694444445 ' +
  '+k=1.0000067 +x_0=219529.584 +y_0=626907.39 +ellps=GRS80 +units=m +no_defs';
const WGS84 = 'EPSG:4326';

// ── Tile service URLs (Esri, public, CORS) ───────────────────────────────────
// NOTE: Esri uses {z}/{y}/{x} ordering (row before column)
const URL_SATELLITE =
  'https://server.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
const URL_STREETS =
  'https://server.arcgisonline.com/arcgis/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}';

const TILE_PX = 256; // standard tile size in pixels

// ── Coordinate helpers ───────────────────────────────────────────────────────

function itmToWgs84(x, y) {
  const [lng, lat] = proj4(ITM, WGS84, [x, y]);
  return { lat, lng };
}

/**
 * Fractional tile address (x, y) for a WGS84 point at zoom level z.
 * floor() gives the integer tile index; the fraction is the pixel offset.
 */
function fracTile(lng, lat, z) {
  const n   = 2 ** z;
  const fx  = (lng + 180) / 360 * n;
  const latR = lat * Math.PI / 180;
  const fy  = (1 - Math.log(Math.tan(latR) + 1 / Math.cos(latR)) / Math.PI) / 2 * n;
  return { fx, fy };
}

/**
 * Pick a zoom level that keeps the tile grid ≤ 5×5 for any valid bbox size.
 * Near Israel (lat ~32°) approximate pixel resolutions:
 *   z=16 ≈ 2.0 m/px   z=17 ≈ 1.0 m/px   z=18 ≈ 0.5 m/px
 */
function chooseTileZoom(extent) {
  const span = Math.max(extent.xmax - extent.xmin, extent.ymax - extent.ymin);
  if (span > 1200) return 16;
  if (span > 600)  return 17;
  return 18;
}

// ── Tile fetching ─────────────────────────────────────────────────────────────

/**
 * Fetch one tile and return an HTMLImageElement backed by a same-origin blob URL.
 * Using blob: URIs prevents the 2-D canvas from being CORS-tainted.
 */
async function loadTile(urlTemplate, z, tx, ty) {
  const url = urlTemplate
    .replace('{z}', z)
    .replace('{y}', ty)
    .replace('{x}', tx);

  const res = await fetch(url, { mode: 'cors' });
  if (!res.ok) throw new Error(`Tile HTTP ${res.status}: ${url}`);

  const blob    = await res.blob();
  const blobUrl = URL.createObjectURL(blob);

  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload  = () => { URL.revokeObjectURL(blobUrl); resolve(img); };
    img.onerror = () => { URL.revokeObjectURL(blobUrl); reject(new Error('tile img load failed')); };
    img.src = blobUrl;
  });
}

// ── Tile stitching + crop ────────────────────────────────────────────────────

/**
 * Fetch all tiles covering `extent` (in ITM metres) from `urlTemplate`,
 * stitch them onto a canvas, and crop to the exact bounding box.
 *
 * @returns {Promise<string>}  base64 PNG data-URL (canvas is un-tainted → safe)
 */
async function stitchTiles(extent, urlTemplate) {
  const z = chooseTileZoom(extent);

  // Convert ITM corners to WGS84
  const nw = itmToWgs84(extent.xmin, extent.ymax); // top-left  (N-West)
  const se = itmToWgs84(extent.xmax, extent.ymin); // bot-right (S-East)

  // Fractional tile addresses for the two corners
  const tlF = fracTile(nw.lng, nw.lat, z);
  const brF = fracTile(se.lng, se.lat, z);

  // Integer tile range
  const tileMinX = Math.floor(tlF.fx);
  const tileMaxX = Math.floor(brF.fx);
  const tileMinY = Math.floor(tlF.fy);
  const tileMaxY = Math.floor(brF.fy);

  const cols = tileMaxX - tileMinX + 1;
  const rows = tileMaxY - tileMinY + 1;

  // ── Stitch ──
  const stitched = document.createElement('canvas');
  stitched.width  = cols * TILE_PX;
  stitched.height = rows * TILE_PX;
  const ctx = stitched.getContext('2d');

  await Promise.all(
    Array.from({ length: cols }, (_, ci) =>
      Array.from({ length: rows }, (_, ri) =>
        loadTile(urlTemplate, z, tileMinX + ci, tileMinY + ri)
          .then(img => ctx.drawImage(img, ci * TILE_PX, ri * TILE_PX))
          .catch(e => console.warn('[MapExporter] tile skip:', e))
      )
    ).flat()
  );

  // ── Crop to exact bbox ──
  // Pixel offsets of the WGS84 corners within the stitched canvas
  const pxNW = {
    x: (tlF.fx - tileMinX) * TILE_PX,
    y: (tlF.fy - tileMinY) * TILE_PX,
  };
  const pxSE = {
    x: (brF.fx - tileMinX) * TILE_PX,
    y: (brF.fy - tileMinY) * TILE_PX,
  };

  const cropX = Math.round(pxNW.x);
  const cropY = Math.round(pxNW.y);
  const cropW = Math.max(Math.round(pxSE.x - pxNW.x), 1);
  const cropH = Math.max(Math.round(pxSE.y - pxNW.y), 1);

  const out = document.createElement('canvas');
  out.width  = cropW;
  out.height = cropH;
  out.getContext('2d').drawImage(stitched, cropX, cropY, cropW, cropH, 0, 0, cropW, cropH);

  return out.toDataURL('image/png');
}

// ── Public API ────────────────────────────────────────────────────────────────

/**
 * Fetch orthophoto + streets/buildings images for the drawn ITM bounding box.
 * Both images are cropped to exactly [x1,y1]–[x2,y2] so the existing
 * pixelToITM() mapping in MissionPage/TakeoffLandingSelector remains accurate.
 *
 * @param {{ x1: number, y1: number, x2: number, y2: number }} bbox
 *   ITM corners as returned by window.govmap.draw()
 *
 * @returns {Promise<{ urlOrtho: string, urlStreets: string }>}
 *   base64 PNG data-URLs safe for <img src>, drawImage(), and fetch().blob()
 */
export async function captureMapImages(bbox) {
  const extent = {
    xmin: Math.min(bbox.x1, bbox.x2),
    xmax: Math.max(bbox.x1, bbox.x2),
    ymin: Math.min(bbox.y1, bbox.y2),
    ymax: Math.max(bbox.y1, bbox.y2),
  };

  // Fetch both tile sets in parallel — each tile fetched independently
  const [urlOrtho, urlStreets] = await Promise.all([
    stitchTiles(extent, URL_SATELLITE),
    stitchTiles(extent, URL_STREETS),
  ]);

  return { urlOrtho, urlStreets };
}
