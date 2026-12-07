/**
 * Persistent local dev-server implementation of MatsyaAI Community Intelligence Network.
 * Mirrors backend/app/api/v1/community.py, admin_community.py, and validation.py
 * using stdlib Node crypto (PBKDF2-SHA256 + HMAC-SHA256), local JSON persistence,
 * and private media storage under data/community_media/.
 */

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const STORE_PATH = path.join(__dirname, '..', '..', 'data', 'community_dev_store.json');
const MEDIA_DIR = path.join(__dirname, '..', '..', 'data', 'community_media');
const AUTH_SECRET = process.env.COMMUNITY_AUTH_SECRET || 'matsya-dev-community-secret-change-in-prod';
const ADMIN_BOOTSTRAP_KEY = process.env.COMMUNITY_ADMIN_BOOTSTRAP_KEY || 'matsya-admin-bootstrap-2026';
const DEFAULT_DEV_ADMIN_PASSWORD = process.env.COMMUNITY_ADMIN_PASSWORD || 'matsya-admin-2026';

const rateHits = new Map();
function allowRequest(key, maxReqs = 60, windowMs = 60000) {
  const now = Date.now();
  const arr = (rateHits.get(key) || []).filter(ts => now - ts < windowMs);
  if (arr.length >= maxReqs) { rateHits.set(key, arr); return false; }
  arr.push(now);
  rateHits.set(key, arr);
  return true;
}

function stripJpegExif(buf) {
  if (!buf || buf.length < 4 || buf[0] !== 0xff || buf[1] !== 0xd8) return buf;
  const chunks = [buf.subarray(0, 2)];
  let pos = 2;
  while (pos + 1 < buf.length) {
    if (buf[pos] !== 0xff) { chunks.push(buf.subarray(pos)); break; }
    while (pos < buf.length && buf[pos] === 0xff) pos += 1;
    if (pos >= buf.length) break;
    const marker = buf[pos++];
    if (marker === 0xd9 || marker === 0xda) { chunks.push(Buffer.from([0xff, marker]), buf.subarray(pos)); break; }
    if (marker === 0x00 || (marker >= 0xd0 && marker <= 0xd7)) { chunks.push(Buffer.from([0xff, marker])); continue; }
    if (pos + 2 > buf.length) break;
    const segLen = buf.readUInt16BE(pos);
    if (segLen < 2 || pos + segLen > buf.length) { chunks.push(Buffer.from([0xff, marker]), buf.subarray(pos)); break; }
    if (marker === 0xfe || (marker >= 0xe1 && marker <= 0xef)) { pos += segLen; continue; }
    chunks.push(Buffer.from([0xff, marker]), buf.subarray(pos, pos + segLen));
    pos += segLen;
  }
  return Buffer.concat(chunks);
}

const MAHARASHTRA_SPECIES = [
  { id: 'pomfret_silver', scientific_name: 'Pampus argenteus', english_name: 'Silver Pomfret', marathi_name: 'पापलेट (सफेद)', category: 'pelagic', plausible_max_kg_per_trip: 1500 },
  { id: 'pomfret_black', scientific_name: 'Parastromateus niger', english_name: 'Black Pomfret', marathi_name: 'हलवा', category: 'pelagic', plausible_max_kg_per_trip: 1500 },
  { id: 'bombay_duck', scientific_name: 'Harpadon nehereus', english_name: 'Bombay Duck', marathi_name: 'बोंबील', category: 'pelagic', plausible_max_kg_per_trip: 2500 },
  { id: 'mackerel', scientific_name: 'Rastrelliger kanagurta', english_name: 'Indian Mackerel', marathi_name: 'बांगडा', category: 'pelagic', plausible_max_kg_per_trip: 3000 },
  { id: 'sardine', scientific_name: 'Sardinella longiceps', english_name: 'Oil Sardine', marathi_name: 'तारली', category: 'pelagic', plausible_max_kg_per_trip: 4000 },
  { id: 'prawn', scientific_name: 'Penaeus / Metapenaeus spp.', english_name: 'Prawn / Shrimp', marathi_name: 'कोळंबी', category: 'crustacean', plausible_max_kg_per_trip: 1200 },
  { id: 'surmai', scientific_name: 'Scomberomorus commerson', english_name: 'Kingfish / Surmai', marathi_name: 'सुरमई', category: 'pelagic', plausible_max_kg_per_trip: 1500 },
  { id: 'rawas', scientific_name: 'Eleutheronema tetradactylum', english_name: 'Indian Salmon (Rawas)', marathi_name: 'रावस', category: 'demersal', plausible_max_kg_per_trip: 800 },
  { id: 'ghol', scientific_name: 'Protonibea diacanthus', english_name: 'Blackspotted Croaker (Ghol)', marathi_name: 'घोळ', category: 'demersal', plausible_max_kg_per_trip: 800 },
  { id: 'koth', scientific_name: 'Otolithoides biauritus', english_name: 'Croaker (Koth / Dhoma)', marathi_name: 'ढोमा / कोथ', category: 'demersal', plausible_max_kg_per_trip: 1500 },
  { id: 'squid', scientific_name: 'Uroteuthis duvaucelii', english_name: 'Squid', marathi_name: 'माकूळ', category: 'cephalopod', plausible_max_kg_per_trip: 1500 },
  { id: 'cuttlefish', scientific_name: 'Sepia pharaonis', english_name: 'Cuttlefish', marathi_name: 'गोट्या माकूळ', category: 'cephalopod', plausible_max_kg_per_trip: 1200 },
  { id: 'tuna', scientific_name: 'Thunnus / Katsuwonus spp.', english_name: 'Yellowfin / Skipjack Tuna', marathi_name: 'कुपा', category: 'pelagic', plausible_max_kg_per_trip: 3000 },
  { id: 'ribbonfish', scientific_name: 'Trichiurus lepturus', english_name: 'Ribbonfish', marathi_name: 'वागटी / बाला', category: 'demersal', plausible_max_kg_per_trip: 3000 },
  { id: 'lobster', scientific_name: 'Panulirus polyphagus', english_name: 'Spiny Lobster', marathi_name: 'शेवंड', category: 'crustacean', plausible_max_kg_per_trip: 400 },
  { id: 'other', scientific_name: 'Unclassified', english_name: 'Other / Mixed Catch', marathi_name: 'इतर', category: 'other', plausible_max_kg_per_trip: 5000 },
];
const SPECIES_MAP = Object.fromEntries(MAHARASHTRA_SPECIES.map(s => [s.id, s]));
const FISHING_METHODS = new Set(['gillnet', 'trawl', 'purse_seine', 'hook_and_line', 'dolnet', 'longline', 'cast_net', 'other']);
const BOAT_CATEGORIES = new Set(['motorized_small', 'mechanized_trawler', 'non_motorized', 'deep_sea_vessel']);

function b64url(buf) {
  return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function fromB64url(str) {
  const pad = '='.repeat((4 - (str.length % 4)) % 4);
  return Buffer.from(str.replace(/-/g, '+').replace(/_/g, '/') + pad, 'base64');
}

function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const dk = crypto.pbkdf2Sync(password, salt, 120000, 32, 'sha256');
  return `pbkdf2_sha256$120000$${b64url(salt)}$${b64url(dk)}`;
}

function verifyPassword(password, stored) {
  try {
    const [scheme, itersS, saltB, dkB] = stored.split('$');
    if (scheme !== 'pbkdf2_sha256') return false;
    const salt = fromB64url(saltB);
    const expected = fromB64url(dkB);
    const actual = crypto.pbkdf2Sync(password, salt, parseInt(itersS, 10), expected.length, 'sha256');
    return crypto.timingSafeEqual(actual, expected);
  } catch {
    return false;
  }
}

function signToken(user) {
  const now = Math.floor(Date.now() / 1000);
  const header = b64url(JSON.stringify({ alg: 'HS256', typ: 'MATSYA' }));
  const payload = b64url(JSON.stringify({
    sub: user.id,
    username: user.username,
    role: user.role,
    ver: user.token_version || 1,
    iat: now,
    exp: now + 168 * 3600,
  }));
  const sig = b64url(crypto.createHmac('sha256', AUTH_SECRET).update(`${header}.${payload}`).digest());
  return `${header}.${payload}.${sig}`;
}

function verifyToken(token) {
  const parts = String(token || '').split('.');
  if (parts.length !== 3) throw new Error('Malformed access token');
  const [h, p, s] = parts;
  const expected = b64url(crypto.createHmac('sha256', AUTH_SECRET).update(`${h}.${p}`).digest());
  if (!crypto.timingSafeEqual(Buffer.from(s), Buffer.from(expected))) throw new Error('Invalid token signature');
  const claims = JSON.parse(fromB64url(p).toString('utf8'));
  if (Math.floor(Date.now() / 1000) >= claims.exp) throw new Error('Token expired');
  return claims;
}

function snapGrid(lat, lon) {
  const res = 0.25;
  const lb = Math.floor(lat / res) * res;
  const nb = Math.floor(lon / res) * res;
  return {
    grid_cell_id: `cell_${lb.toFixed(2)}_${nb.toFixed(2)}_${res}`,
    latitude: Number((lb + res / 2).toFixed(4)),
    longitude: Number((nb + res / 2).toFixed(4)),
  };
}

function haversineKm(lat1, lon1, lat2, lon2) {
  const toRad = d => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
}

function districtBand(lat) {
  if (lat < 16.5) return 'Sindhudurg';
  if (lat < 17.5) return 'Ratnagiri';
  if (lat < 18.5) return 'Raigad';
  if (lat < 19.4) return 'Mumbai/Thane';
  return 'Palghar';
}

function loadStore() {
  let store = { users: [], trips: [], media: [], contributions: [], verification_logs: [] };
  if (fs.existsSync(STORE_PATH)) {
    try {
      store = JSON.parse(fs.readFileSync(STORE_PATH, 'utf8'));
    } catch { /* re-init */ }
  }
  store.users = store.users || [];
  store.trips = store.trips || [];
  store.media = store.media || [];
  store.contributions = store.contributions || [];
  store.verification_logs = store.verification_logs || [];

  // Ensure a dev administrator account exists for verification testing
  if (!store.users.some(u => u.role === 'admin' && u.is_active)) {
    const nowIso = new Date().toISOString();
    store.users.push({
      id: crypto.randomUUID(),
      username: 'admin',
      password_hash: hashPassword(DEFAULT_DEV_ADMIN_PASSWORD),
      role: 'admin',
      display_name: 'MatsyaAI Reviewer',
      home_district: 'Mumbai',
      preferred_language: 'en',
      consent_data_collection: true,
      consent_ml_training: false,
      consent_updated_at: nowIso,
      reliability_score: 1.0,
      token_version: 1,
      is_active: true,
      created_at: nowIso,
      updated_at: nowIso,
    });
    saveStore(store);
  }
  return store;
}

function saveStore(store) {
  fs.mkdirSync(path.dirname(STORE_PATH), { recursive: true });
  fs.writeFileSync(STORE_PATH, JSON.stringify(store, null, 2), 'utf8');
}

function sanitizeUser(u) {
  return {
    id: u.id,
    username: u.username,
    role: u.role,
    display_name: u.display_name,
    home_district: u.home_district || null,
    preferred_language: u.preferred_language || 'en',
    consent_data_collection: Boolean(u.consent_data_collection),
    consent_ml_training: Boolean(u.consent_ml_training),
    consent_updated_at: u.consent_updated_at || null,
    reliability_score: u.reliability_score ?? 0.5,
    created_at: u.created_at,
  };
}

function readBodyBuffer(req, maxBytes = 6 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on('data', chunk => {
      total += chunk.length;
      if (total > maxBytes) {
        reject(new Error('Payload too large'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

function parseMultipartFile(buf, contentType) {
  const m = String(contentType || '').match(/boundary=([^\s;]+)/i);
  if (!m) return null;
  const boundary = `--${m[1].replace(/^"|"$/g, '')}`;
  const bIdx = buf.indexOf(boundary);
  if (bIdx === -1) return null;
  const headerEnd = buf.indexOf('\r\n\r\n', bIdx);
  if (headerEnd === -1) return null;
  const nextBoundary = buf.indexOf(`\r\n${boundary}`, headerEnd + 4);
  if (nextBoundary === -1) return null;
  return buf.subarray(headerEnd + 4, nextBoundary);
}

function detectImageMime(buf) {
  if (buf.length >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff) return { mime: 'image/jpeg', ext: '.jpg' };
  if (buf.length >= 8 && buf.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) return { mime: 'image/png', ext: '.png' };
  if (buf.length >= 12 && buf.subarray(0, 4).toString('ascii') === 'RIFF' && buf.subarray(8, 12).toString('ascii') === 'WEBP') return { mime: 'image/webp', ext: '.webp' };
  return null;
}

function sendJson(res, status, data) {
  res.setHeader('Content-Type', 'application/json');
  res.writeHead(status);
  res.end(JSON.stringify(data));
}

function validateAndScoreTrip(payload, existingTrips, user, gfwGridSet) {
  const hardErrors = [];
  const softFlags = [];
  const lat = Number(payload.fishing_latitude);
  const lon = Number(payload.fishing_longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    hardErrors.push('Valid WGS84 coordinates are required.');
  } else if (lat < 14.5 || lat > 21.0 || lon < 70.5 || lon > 74.5) {
    softFlags.push('outside_maharashtra_region');
  }

  const todayStr = new Date().toISOString().slice(0, 10);
  const tripDate = String(payload.trip_date || '').slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(tripDate)) {
    hardErrors.push('Valid trip_date (YYYY-MM-DD) is required.');
  } else if (tripDate > todayStr) {
    hardErrors.push('trip_date cannot be in the future.');
  }

  const depT = payload.departure_time ? Date.parse(payload.departure_time) : NaN;
  const retT = payload.return_time ? Date.parse(payload.return_time) : NaN;
  if (Number.isFinite(depT) && depT > Date.now()) hardErrors.push('departure_time cannot be in the future.');
  if (Number.isFinite(retT) && retT > Date.now()) hardErrors.push('return_time cannot be in the future.');
  if (Number.isFinite(depT) && Number.isFinite(retT) && retT < depT) hardErrors.push('return_time cannot be earlier than departure_time.');

  const dur = Number(payload.fishing_duration_hours);
  if (!Number.isFinite(dur) || dur <= 0 || dur > 168) {
    hardErrors.push('fishing_duration_hours must be > 0 and <= 168.');
  } else if (dur > 48) {
    softFlags.push('unusually_long_trip_duration');
  }

  if (!String(payload.departure_location || '').trim()) hardErrors.push('departure_location is required.');
  const method = String(payload.fishing_method || '').toLowerCase();
  if (!FISHING_METHODS.has(method)) hardErrors.push('Invalid fishing_method.');
  const boat = String(payload.boat_category || '').toLowerCase();
  if (!BOAT_CATEGORIES.has(boat)) hardErrors.push('Invalid boat_category.');

  const isZero = Boolean(payload.is_zero_catch);
  const catchesIn = Array.isArray(payload.catches) ? payload.catches : [];
  let totalKg = 0;
  const normalizedCatches = [];
  if (isZero) {
    if (catchesIn.some(c => Number(c.quantity_kg || 0) > 0)) {
      hardErrors.push('Zero-catch trips cannot contain positive catch quantities.');
    }
  } else {
    if (catchesIn.length === 0) hardErrors.push('Provide at least one species catch or select zero-catch.');
    for (const c of catchesIn) {
      const sp = SPECIES_MAP[c.species_id];
      const qty = Number(c.quantity_kg);
      if (!sp) { hardErrors.push(`Unknown species_id: ${c.species_id}`); continue; }
      if (!Number.isFinite(qty) || qty <= 0) { hardErrors.push(`Catch quantity for ${c.species_id} must be > 0 kg.`); continue; }
      totalKg += qty;
      if (qty > sp.plausible_max_kg_per_trip) softFlags.push(`implausible_species_quantity:${sp.id}`);
      normalizedCatches.push({
        id: normalizedCatches.length + 1,
        species_id: sp.id,
        species_english: sp.english_name,
        species_marathi: sp.marathi_name,
        quantity_kg: Number(qty.toFixed(3)),
        notes: c.notes || null,
      });
    }
  }

  const cpue = dur > 0 ? Number((totalKg / dur).toFixed(4)) : 0;
  if (!isZero && cpue > 250) softFlags.push('implausible_cpue_rate');
  if (boat === 'non_motorized' && dur > 18) softFlags.push('non_motorized_long_duration');

  for (const prev of existingTrips) {
    if (prev.is_deleted) continue;
    if (prev.contributor_id === user.id && prev.trip_date === tripDate && haversineKm(lat, lon, prev.fishing_latitude, prev.fishing_longitude) <= 2) {
      softFlags.push('potential_duplicate_same_day_location');
      break;
    }
  }

  const snapped = snapGrid(lat, lon);
  const aisPresent = gfwGridSet.has(snapped.grid_cell_id);
  let nearbyVerified = 0;
  for (const prev of existingTrips) {
    if (!prev.is_deleted && prev.verification_status === 'verified' && haversineKm(lat, lon, prev.fishing_latitude, prev.fishing_longitude) <= 35) {
      nearbyVerified += 1;
    }
  }
  const crossValidation = {
    grid_cell_id: snapped.grid_cell_id,
    ais_activity_present: aisPresent,
    ais_absence_penalty: false,
    ais_note: aisPresent
      ? 'AIS presence corroborates commercial traffic.'
      : 'No AIS traffic recorded in cell; valid small-scale boats commonly lack AIS.',
    nearby_verified_reports_35km: nearbyVerified,
    corroboration_status: aisPresent && nearbyVerified > 0
      ? 'ais_and_community_corroborated'
      : aisPresent
        ? 'historical_ais_present'
        : nearbyVerified > 0
          ? 'nearby_community_corroborated'
          : 'artisanal_no_ais_uncorroborated',
  };

  const gpsScore = payload.gps_source === 'gps' ? 1.0 : 0.55;
  const obs = payload.observation || {};
  const optFields = [payload.return_location, payload.departure_time, payload.return_time, obs.sea_condition, obs.water_appearance, obs.weather_condition, obs.wind_condition];
  const compScore = Math.min(1, 0.4 + 0.5 * (optFields.filter(v => v !== null && v !== undefined && v !== '').length / optFields.length));
  const plausScore = Math.max(0, 1 - 0.25 * softFlags.length);
  const qualityScore = Number((0.30 * gpsScore + 0.25 * compScore + 0.25 * plausScore + 0.20 * (user.reliability_score ?? 0.5)).toFixed(4));

  return {
    valid: hardErrors.length === 0,
    hardErrors,
    softFlags: Array.from(new Set(softFlags)),
    recommendedStatus: softFlags.length > 0 ? 'flagged' : 'pending',
    snapped,
    totalKg: Number(totalKg.toFixed(3)),
    cpue,
    normalizedCatches,
    crossValidation,
    qualityScore,
  };
}

function buildCoverageStats(store) {
  const active = store.trips.filter(t => !t.is_deleted);
  const verified = active.filter(t => t.verification_status === 'verified');
  const pending = active.filter(t => t.verification_status === 'pending');
  const flagged = active.filter(t => t.verification_status === 'flagged');
  const rejected = active.filter(t => t.verification_status === 'rejected');

  const cellCounts = {};
  const regionCounts = {};
  const monthCounts = {};
  const methodCounts = {};
  const boatCounts = {};
  const contribCounts = {};

  for (const t of verified) {
    cellCounts[t.grid_cell_id] = (cellCounts[t.grid_cell_id] || 0) + 1;
    const reg = districtBand(t.fishing_latitude);
    regionCounts[reg] = (regionCounts[reg] || 0) + 1;
    const m = String(t.trip_date || '').slice(0, 7);
    if (m) monthCounts[m] = (monthCounts[m] || 0) + 1;
    methodCounts[t.fishing_method] = (methodCounts[t.fishing_method] || 0) + 1;
    boatCounts[t.boat_category] = (boatCounts[t.boat_category] || 0) + 1;
    contribCounts[t.contributor_id] = (contribCounts[t.contributor_id] || 0) + 1;
  }

  const nVer = verified.length;
  const cellsWithObs = Object.keys(cellCounts).length;
  const cellsSufficient = Object.values(cellCounts).filter(c => c >= 3).length;
  const uniqueVer = Object.keys(contribCounts).length;
  const zeroCnt = verified.filter(t => t.is_zero_catch).length;
  const zeroRatio = nVer > 0 ? Number((zeroCnt / nVer).toFixed(4)) : 0;

  const sortedC = Object.values(contribCounts).sort((a, b) => b - a);
  const top1 = nVer > 0 && sortedC.length ? Number((sortedC[0] / nVer).toFixed(4)) : 0;
  const top3 = nVer > 0 && sortedC.length ? Number((sortedC.slice(0, 3).reduce((a, b) => a + b, 0) / nVer).toFixed(4)) : 0;
  const hhi = nVer > 0 && sortedC.length ? Number(sortedC.reduce((a, c) => a + (c / nVer) ** 2, 0).toFixed(4)) : 0;

  const alerts = [];
  if (nVer === 0) alerts.push('no_verified_community_data');
  else {
    if (nVer < 50) alerts.push('insufficient_verified_sample_size');
    if (uniqueVer < 5) alerts.push('low_unique_contributor_count');
    if (top1 > 0.45 && uniqueVer > 1) alerts.push('high_single_contributor_concentration');
    if (nVer >= 10 && zeroRatio < 0.05) alerts.push('possible_success_only_reporting_bias');
  }

  return {
    total_submitted: active.length,
    total_verified: nVer,
    total_pending: pending.length,
    total_flagged: flagged.length,
    total_rejected: rejected.length,
    unique_contributors_total: new Set(active.map(t => t.contributor_id)).size,
    unique_contributors_verified: uniqueVer,
    spatial_coverage_cells: cellsWithObs,
    spatial_coverage_sufficient_cells: cellsSufficient,
    spatial_coverage_pct: Number(((cellsWithObs / 97) * 100).toFixed(2)),
    insufficient_observation_cells: Math.max(0, 97 - cellsSufficient),
    regional_distribution: regionCounts,
    monthly_distribution: monthCounts,
    zero_catch_ratio: zeroRatio,
    contributor_concentration: { top1_share: top1, top3_share: top3, hhi },
    fishing_method_distribution: methodCounts,
    boat_category_distribution: boatCounts,
    bias_alerts: alerts,
    dataset_quality_status: nVer === 0 ? 'NO_VERIFIED_DATA' : 'INSUFFICIENT_FOR_TRAINING',
    operating_mode: 'BASELINE_MODE',
    baseline_model_active: true,
  };
}

function buildAggregatedMap(store, delayHours = 72) {
  const minReports = 5;
  const minContribs = 3;
  const cutoffMs = Date.now() - Math.max(0, delayHours) * 3600 * 1000;
  const grouped = {};
  let delayed = 0;
  for (const t of store.trips) {
    if (t.is_deleted || t.verification_status !== 'verified') continue;
    const repMs = t.reported_at ? Date.parse(t.reported_at) : Date.parse(t.trip_date);
    if (Number.isFinite(repMs) && repMs > cutoffMs) { delayed += 1; continue; }
    grouped[t.grid_cell_id] = grouped[t.grid_cell_id] || [];
    grouped[t.grid_cell_id].push(t);
  }
  const bandOf = n => (n >= 25 ? '25+' : n >= 10 ? '10-24' : n >= 5 ? '5-9' : '3-4');
  const cells = [];
  let suppressed = 0;
  for (const [cellId, items] of Object.entries(grouped).sort()) {
    const contribs = new Set(items.map(i => i.contributor_id));
    if (items.length < minReports || contribs.size < minContribs) {
      suppressed += 1;
      continue;
    }
    const snapped = snapGrid(items[0].fishing_latitude, items[0].fishing_longitude);
    const cpues = items.map(i => Number(i.cpue_kg_per_hour || 0));
    const spCounts = {};
    for (const i of items) {
      for (const c of i.catches || []) {
        spCounts[c.species_english] = (spCounts[c.species_english] || 0) + 1;
      }
    }
    const topSpecies = Object.entries(spCounts).sort((a, b) => b[1] - a[1]).slice(0, 3).map(e => e[0]);
    const latestMonth = items.map(i => String(i.trip_date || '').slice(0, 7)).sort().slice(-1)[0];
    cells.push({
      grid_cell_id: cellId,
      latitude: snapped.latitude,
      longitude: snapped.longitude,
      observation_band: bandOf(items.length),
      mean_cpue_kg_per_hour: Math.round(cpues.reduce((a, b) => a + b, 0) / cpues.length),
      top_species: topSpecies,
      confidence: items.length >= 12 && contribs.size >= 5 ? 'high' : 'moderate',
      latest_observation_month: latestMonth,
      source_label: 'Fisherman-Reported (Aggregated)',
    });
  }
  return {
    source_type: 'community_reported_aggregated',
    privacy_thresholds: { min_verified_reports: minReports, min_unique_contributors: minContribs, temporal_delay_hours: delayHours },
    published_cell_count: cells.length,
    suppressed_insufficient_cell_count: suppressed,
    delayed_pending_privacy_window_count: delayed,
    cells,
  };
}

function getAuthUser(req, store) {
  const auth = req.headers.authorization || '';
  if (!auth.toLowerCase().startsWith('bearer ')) return null;
  try {
    const claims = verifyToken(auth.slice(7).trim());
    const user = store.users.find(u => u.id === claims.sub && u.is_active) || null;
    if (!user || Number(claims.ver || 0) !== Number(user.token_version || 1)) return null;
    return user;
  } catch {
    return null;
  }
}

async function handleCommunityRequest(req, res, url, baseMapData) {
  const p = url.pathname;
  if (!p.startsWith('/api/v1/community') && !p.startsWith('/api/v1/admin/community')) {
    return false;
  }

  const store = loadStore();
  const gfwGridSet = new Set((baseMapData?.predictions || []).filter(c => c.predicted_apparent_fishing_binary === 1).map(c => c.grid_cell_id));

  if (p === '/api/v1/community/species' && req.method === 'GET') {
    sendJson(res, 200, { species: MAHARASHTRA_SPECIES });
    return true;
  }

  if (p === '/api/v1/community/map/aggregated' && req.method === 'GET') {
    sendJson(res, 200, buildAggregatedMap(store));
    return true;
  }

  if (p === '/api/v1/community/auth/register' && req.method === 'POST') {
    const clientIp = req.socket?.remoteAddress || 'unknown';
    if (!allowRequest(`auth:${clientIp}`, 15)) { sendJson(res, 429, { detail: 'Rate limit exceeded' }); return true; }
    const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
    if (!body.consent_data_collection) {
      sendJson(res, 400, { detail: 'Explicit data collection consent is required.' });
      return true;
    }
    const uname = String(body.username || '').trim().toLowerCase();
    if (!uname || !body.password || String(body.password).length < 6 || !body.display_name) {
      sendJson(res, 422, { detail: 'Username, password (>=6 chars), and display_name are required.' });
      return true;
    }
    if (store.users.some(u => u.username === uname)) {
      sendJson(res, 409, { detail: 'Username is already registered' });
      return true;
    }
    let role = 'fisherman';
    if (body.admin_bootstrap_key) {
      if (body.admin_bootstrap_key !== ADMIN_BOOTSTRAP_KEY) {
        sendJson(res, 403, { detail: 'Invalid administrator bootstrap key' });
        return true;
      }
      role = 'admin';
    }
    const now = new Date().toISOString();
    const user = {
      id: crypto.randomUUID(),
      username: uname,
      password_hash: hashPassword(body.password),
      role,
      display_name: String(body.display_name).trim(),
      home_district: body.home_district || null,
      preferred_language: body.preferred_language === 'mr' ? 'mr' : 'en',
      consent_data_collection: Boolean(body.consent_data_collection),
      consent_ml_training: Boolean(body.consent_ml_training),
      consent_updated_at: now,
      reliability_score: 0.5,
      token_version: 1,
      is_active: true,
      created_at: now,
      updated_at: now,
    };
    store.users.push(user);
    saveStore(store);
    sendJson(res, 201, { access_token: signToken(user), token_type: 'bearer', user: sanitizeUser(user) });
    return true;
  }

  if (p === '/api/v1/community/auth/login' && req.method === 'POST') {
    const clientIp = req.socket?.remoteAddress || 'unknown';
    if (!allowRequest(`auth:${clientIp}`, 15)) { sendJson(res, 429, { detail: 'Rate limit exceeded' }); return true; }
    const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
    const uname = String(body.username || '').trim().toLowerCase();
    const user = store.users.find(u => u.username === uname && u.is_active);
    if (!user || !verifyPassword(String(body.password || ''), user.password_hash)) {
      sendJson(res, 401, { detail: 'Invalid username or password' });
      return true;
    }
    sendJson(res, 200, { access_token: signToken(user), token_type: 'bearer', user: sanitizeUser(user) });
    return true;
  }

  const user = getAuthUser(req, store);
  if (!user) {
    sendJson(res, 401, { detail: 'Authentication required' });
    return true;
  }
  const reqHost = req.socket?.remoteAddress || 'unknown';
  if (!allowRequest(`${reqHost}:${user.id}`, 60)) {
    sendJson(res, 429, { detail: 'Rate limit exceeded' });
    return true;
  }
  if (p.startsWith('/api/v1/community/trips') || p.startsWith('/api/v1/community/media') || p.startsWith('/api/v1/community/profile') || p.startsWith('/api/v1/admin/community')) {
    res.setHeader('Cache-Control', 'private, no-store');
  }

  if (p === '/api/v1/community/auth/logout' && req.method === 'POST') {
    user.token_version = (user.token_version || 1) + 1;
    saveStore(store);
    sendJson(res, 200, { status: 'logged_out', token_version: user.token_version });
    return true;
  }

  if (p === '/api/v1/community/profile' && req.method === 'GET') {
    const myTrips = store.trips.filter(t => t.contributor_id === user.id && !t.is_deleted);
    const pts = store.contributions.filter(c => c.contributor_id === user.id).reduce((a, b) => a + b.points_awarded, 0);
    sendJson(res, 200, {
      user: sanitizeUser(user),
      stats: {
        total_submissions: myTrips.length,
        verified_trips: myTrips.filter(t => t.verification_status === 'verified').length,
        pending_submissions: myTrips.filter(t => t.verification_status === 'pending' || t.verification_status === 'flagged').length,
        rejected_submissions: myTrips.filter(t => t.verification_status === 'rejected').length,
        contribution_points: pts,
      },
    });
    return true;
  }

  if (p === '/api/v1/community/profile/consent' && req.method === 'PATCH') {
    const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
    if (body.preferred_language === 'en' || body.preferred_language === 'mr') user.preferred_language = body.preferred_language;
    if (body.home_district !== undefined) user.home_district = body.home_district;
    if (typeof body.consent_data_collection === 'boolean') {
      user.consent_data_collection = body.consent_data_collection;
      if (!user.consent_data_collection) user.consent_ml_training = false;
    }
    if (typeof body.consent_ml_training === 'boolean') {
      if (body.consent_ml_training && !user.consent_data_collection) {
        sendJson(res, 400, { detail: 'Data collection consent required before ML training consent.' });
        return true;
      }
      user.consent_ml_training = body.consent_ml_training;
    }
    user.consent_updated_at = new Date().toISOString();
    user.updated_at = user.consent_updated_at;
    saveStore(store);
    sendJson(res, 200, { user: sanitizeUser(user) });
    return true;
  }

  if (p === '/api/v1/community/account' && req.method === 'DELETE') {
    const resolvedRoot = path.resolve(MEDIA_DIR);
    for (const t of store.trips) {
      if (t.contributor_id === user.id) {
        for (const m of store.media.filter(x => x.trip_id === t.id)) {
          try {
            const fp = path.resolve(m.storage_path);
            if (fp.startsWith(resolvedRoot) && fs.existsSync(fp)) fs.unlinkSync(fp);
          } catch { /* ignore */ }
        }
        store.media = store.media.filter(x => x.trip_id !== t.id);
        const s = snapGrid(t.fishing_latitude, t.fishing_longitude);
        t.fishing_latitude = s.latitude;
        t.fishing_longitude = s.longitude;
        t.departure_location = 'Deleted Account';
        t.media = [];
        t.is_deleted = true;
      }
    }
    user.username = `deleted_${user.id.slice(0, 8)}`;
    user.display_name = 'Deleted Contributor';
    user.home_district = null;
    user.token_version = (user.token_version || 1) + 1;
    user.is_active = false;
    user.consent_data_collection = false;
    user.consent_ml_training = false;
    saveStore(store);
    sendJson(res, 200, { status: 'deleted', user_id: user.id });
    return true;
  }

  if (p === '/api/v1/community/contributions' && req.method === 'GET') {
    const hist = store.contributions.filter(c => c.contributor_id === user.id).sort((a, b) => b.created_at.localeCompare(a.created_at));
    sendJson(res, 200, {
      total_points: hist.reduce((a, b) => a + b.points_awarded, 0),
      history: hist,
    });
    return true;
  }

  if (p === '/api/v1/community/trips' && req.method === 'POST') {
    if (!user.consent_data_collection) {
      sendJson(res, 403, { detail: 'Active data collection consent required.' });
      return true;
    }
    const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
    const dup = store.trips.find(t => t.client_submission_id === body.client_submission_id && !t.is_deleted);
    if (dup) {
      if (dup.contributor_id !== user.id) {
        sendJson(res, 409, { detail: 'Conflicting client_submission_id' });
        return true;
      }
      sendJson(res, 201, { trip: dup, deduplicated: true });
      return true;
    }
    const val = validateAndScoreTrip(body, store.trips, user, gfwGridSet);
    if (!val.valid) {
      sendJson(res, 422, { detail: { errors: val.hardErrors } });
      return true;
    }
    const now = new Date().toISOString();
    const trip = {
      id: crypto.randomUUID(),
      client_submission_id: body.client_submission_id,
      contributor_id: user.id,
      trip_date: String(body.trip_date).slice(0, 10),
      departure_location: String(body.departure_location).trim(),
      fishing_latitude: Number(body.fishing_latitude),
      fishing_longitude: Number(body.fishing_longitude),
      grid_cell_id: val.snapped.grid_cell_id,
      gps_source: body.gps_source === 'gps' ? 'gps' : 'map_manual',
      gps_accuracy_m: body.gps_accuracy_m ?? null,
      return_location: body.return_location || null,
      departure_time: body.departure_time || null,
      return_time: body.return_time || null,
      fishing_duration_hours: Number(body.fishing_duration_hours),
      fishing_method: String(body.fishing_method).toLowerCase(),
      boat_category: String(body.boat_category).toLowerCase(),
      is_zero_catch: Boolean(body.is_zero_catch),
      total_catch_kg: val.totalKg,
      cpue_kg_per_hour: val.cpue,
      verification_status: val.recommendedStatus,
      quality_score: val.qualityScore,
      quality_flags: val.softFlags,
      cross_validation: val.crossValidation,
      auto_env_context: body.auto_env_context || {},
      version: 1,
      reported_at: now,
      is_deleted: false,
      created_at: now,
      updated_at: now,
      catches: val.normalizedCatches,
      observation: body.observation || null,
      media: [],
    };
    store.trips.push(trip);
    saveStore(store);
    sendJson(res, 201, { trip, deduplicated: false });
    return true;
  }

  if (p === '/api/v1/community/trips/me' && req.method === 'GET') {
    const myTrips = store.trips.filter(t => t.contributor_id === user.id && !t.is_deleted).sort((a, b) => b.created_at.localeCompare(a.created_at));
    sendJson(res, 200, { trips: myTrips });
    return true;
  }

  const tripMediaMatch = p.match(/^\/api\/v1\/community\/trips\/([^/]+)\/media$/);
  if (tripMediaMatch && req.method === 'POST') {
    const trip = store.trips.find(t => t.id === tripMediaMatch[1] && !t.is_deleted);
    if (!trip) { sendJson(res, 404, { detail: 'Trip not found' }); return true; }
    if (trip.contributor_id !== user.id && user.role !== 'admin') { sendJson(res, 403, { detail: 'Access denied' }); return true; }
    const raw = await readBodyBuffer(req, 6 * 1024 * 1024);
    const fileBuf = parseMultipartFile(raw, req.headers['content-type']);
    if (!fileBuf || fileBuf.length > 5 * 1024 * 1024) {
      sendJson(res, 400, { detail: 'Valid image file (<=5MB) required' });
      return true;
    }
    const detected = detectImageMime(fileBuf);
    if (!detected) { sendJson(res, 415, { detail: 'Only JPEG, PNG, or WEBP accepted' }); return true; }
    const cleanBuf = detected.mime === 'image/jpeg' ? stripJpegExif(fileBuf) : fileBuf;
    const sha256 = crypto.createHash('sha256').update(cleanBuf).digest('hex');
    const existingM = store.media.find(x => x.trip_id === trip.id && x.sha256_hash === sha256);
    if (existingM) {
      sendJson(res, 201, { media: { id: existingM.id, media_type: existingM.media_type, file_size_bytes: existingM.file_size_bytes, uploaded_at: existingM.uploaded_at, url: existingM.url }, deduplicated: true });
      return true;
    }
    fs.mkdirSync(MEDIA_DIR, { recursive: true });
    const mediaId = crypto.randomUUID();
    const fpath = path.resolve(MEDIA_DIR, `${mediaId}${detected.ext}`);
    fs.writeFileSync(fpath, cleanBuf);
    const mediaRec = {
      id: mediaId,
      trip_id: trip.id,
      storage_path: fpath,
      media_type: detected.mime,
      file_size_bytes: cleanBuf.length,
      sha256_hash: sha256,
      uploaded_at: new Date().toISOString(),
      url: `/api/v1/community/media/${mediaId}`,
    };
    store.media.push(mediaRec);
    trip.media = trip.media || [];
    trip.media.push({ id: mediaRec.id, media_type: mediaRec.media_type, file_size_bytes: mediaRec.file_size_bytes, uploaded_at: mediaRec.uploaded_at, url: mediaRec.url });
    saveStore(store);
    sendJson(res, 201, { media: trip.media[trip.media.length - 1] });
    return true;
  }

  const mediaGetMatch = p.match(/^\/api\/v1\/community\/media\/([^/]+)$/);
  if (mediaGetMatch && req.method === 'GET') {
    const m = store.media.find(x => x.id === mediaGetMatch[1]);
    if (!m) { sendJson(res, 404, { detail: 'Media not found' }); return true; }
    const trip = store.trips.find(t => t.id === m.trip_id && !t.is_deleted);
    if (!trip || (trip.contributor_id !== user.id && user.role !== 'admin')) {
      sendJson(res, 403, { detail: 'Access denied' });
      return true;
    }
    if (!fs.existsSync(m.storage_path)) { sendJson(res, 404, { detail: 'Media missing on disk' }); return true; }
    res.setHeader('Content-Type', m.media_type);
    res.writeHead(200);
    res.end(fs.readFileSync(m.storage_path));
    return true;
  }

  const tripByIdMatch = p.match(/^\/api\/v1\/community\/trips\/([^/]+)$/);
  if (tripByIdMatch && (req.method === 'GET' || req.method === 'PUT')) {
    const trip = store.trips.find(t => t.id === tripByIdMatch[1] && !t.is_deleted);
    if (!trip) { sendJson(res, 404, { detail: 'Trip not found' }); return true; }
    if (trip.contributor_id !== user.id && user.role !== 'admin') {
      sendJson(res, 403, { detail: 'Access denied to private fishing trip details' });
      return true;
    }
    if (req.method === 'GET') {
      sendJson(res, 200, { trip });
      return true;
    }
    if (trip.verification_status === 'verified') {
      sendJson(res, 409, { detail: 'Verified trips cannot be edited' });
      return true;
    }
    const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
    if (body.expected_version !== undefined && body.expected_version !== null && body.expected_version !== (trip.version || 1)) {
      sendJson(res, 409, { detail: 'Trip version conflict. Refresh and retry.' });
      return true;
    }
    const val = validateAndScoreTrip(body, [], user, gfwGridSet);
    if (!val.valid) { sendJson(res, 422, { detail: { errors: val.hardErrors } }); return true; }
    const prevStatus = trip.verification_status;
    store.verification_logs.push({
      id: store.verification_logs.length + 1,
      trip_id: trip.id,
      reviewer_id: user.id,
      previous_status: prevStatus,
      new_status: val.recommendedStatus,
      verification_notes: 'Contributor edited pending submission',
      created_at: new Date().toISOString(),
    });
    Object.assign(trip, {
      trip_date: String(body.trip_date).slice(0, 10),
      departure_location: String(body.departure_location).trim(),
      fishing_latitude: Number(body.fishing_latitude),
      fishing_longitude: Number(body.fishing_longitude),
      grid_cell_id: val.snapped.grid_cell_id,
      gps_source: body.gps_source === 'gps' ? 'gps' : 'map_manual',
      gps_accuracy_m: body.gps_accuracy_m ?? null,
      return_location: body.return_location || null,
      departure_time: body.departure_time || null,
      return_time: body.return_time || null,
      fishing_duration_hours: Number(body.fishing_duration_hours),
      fishing_method: String(body.fishing_method).toLowerCase(),
      boat_category: String(body.boat_category).toLowerCase(),
      is_zero_catch: Boolean(body.is_zero_catch),
      total_catch_kg: val.totalKg,
      cpue_kg_per_hour: val.cpue,
      verification_status: val.recommendedStatus,
      quality_score: val.qualityScore,
      quality_flags: val.softFlags,
      cross_validation: val.crossValidation,
      catches: val.normalizedCatches,
      observation: body.observation || null,
      version: (trip.version || 1) + 1,
      updated_at: new Date().toISOString(),
    });
    saveStore(store);
    sendJson(res, 200, { trip });
    return true;
  }

  // --- Admin RBAC routes ---
  if (p.startsWith('/api/v1/admin/community')) {
    if (user.role !== 'admin') {
      sendJson(res, 403, { detail: 'Administrator role required' });
      return true;
    }

    if (p === '/api/v1/admin/community/pending' && req.method === 'GET') {
      const statusFilter = url.searchParams.get('status');
      const items = store.trips
        .filter(t => !t.is_deleted && (statusFilter ? t.verification_status === statusFilter : (t.verification_status === 'pending' || t.verification_status === 'flagged')))
        .sort((a, b) => b.created_at.localeCompare(a.created_at))
        .map(t => {
          const c = store.users.find(u => u.id === t.contributor_id);
          return {
            ...t,
            contributor: c ? { id: c.id, display_name: c.display_name, home_district: c.home_district, reliability_score: c.reliability_score, consent_ml_training: c.consent_ml_training } : null,
          };
        });
      sendJson(res, 200, { count: items.length, trips: items });
      return true;
    }

    const adminTripMatch = p.match(/^\/api\/v1\/admin\/community\/trips\/([^/]+)$/);
    if (adminTripMatch && req.method === 'GET') {
      const trip = store.trips.find(t => t.id === adminTripMatch[1] && !t.is_deleted);
      if (!trip) { sendJson(res, 404, { detail: 'Trip not found' }); return true; }
      const c = store.users.find(u => u.id === trip.contributor_id);
      const logs = store.verification_logs.filter(l => l.trip_id === trip.id).sort((a, b) => b.created_at.localeCompare(a.created_at));
      sendJson(res, 200, {
        trip: {
          ...trip,
          contributor: c ? { id: c.id, display_name: c.display_name, home_district: c.home_district, reliability_score: c.reliability_score, consent_ml_training: c.consent_ml_training } : null,
          verification_logs: logs,
        },
      });
      return true;
    }

    const verifyMatch = p.match(/^\/api\/v1\/admin\/community\/trips\/([^/]+)\/verify$/);
    if (verifyMatch && req.method === 'PATCH') {
      const trip = store.trips.find(t => t.id === verifyMatch[1] && !t.is_deleted);
      if (!trip) { sendJson(res, 404, { detail: 'Trip not found' }); return true; }
      const body = JSON.parse((await readBodyBuffer(req)).toString('utf8') || '{}');
      if (body.expected_version !== undefined && body.expected_version !== null && body.expected_version !== (trip.version || 1)) {
        sendJson(res, 409, { detail: 'Trip version conflict. Refresh and retry.' });
        return true;
      }
      if (!['pending', 'verified', 'rejected', 'flagged'].includes(body.new_status)) {
        sendJson(res, 422, { detail: 'Invalid verification status' });
        return true;
      }
      const prevStatus = trip.verification_status;
      trip.verification_status = body.new_status;
      trip.version = (trip.version || 1) + 1;
      trip.updated_at = new Date().toISOString();
      store.verification_logs.push({
        id: store.verification_logs.length + 1,
        trip_id: trip.id,
        reviewer_id: user.id,
        previous_status: prevStatus,
        new_status: body.new_status,
        verification_notes: body.verification_notes || null,
        created_at: trip.updated_at,
      });

      const contrib = store.users.find(u => u.id === trip.contributor_id);
      let pointsNow = 0;
      if (contrib && (body.new_status === 'verified' || body.new_status === 'rejected')) {
        const uTrips = store.trips.filter(t => t.contributor_id === contrib.id && !t.is_deleted);
        const verCnt = uTrips.filter(t => t.verification_status === 'verified').length;
        const rejCnt = uTrips.filter(t => t.verification_status === 'rejected').length;
        contrib.reliability_score = Number(((verCnt + 2) / (verCnt + rejCnt + 4)).toFixed(4));

        if (body.new_status === 'verified') {
          const existingCodes = new Set(store.contributions.filter(x => x.contributor_id === contrib.id && x.trip_id === trip.id).map(x => x.reason_code));
          const awards = [
            { reason_code: 'trip_completed', points_awarded: 10, reason: 'Verified trip observation' },
            { reason_code: 'catch_detail', points_awarded: 5, reason: trip.is_zero_catch ? 'Zero-catch documentation' : 'Species catch documentation' },
          ];
          if (trip.gps_source === 'gps') awards.push({ reason_code: 'gps_supported', points_awarded: 10, reason: 'GPS-supported location' });
          if ((trip.media || []).length > 0) awards.push({ reason_code: 'photo_evidence', points_awarded: 5, reason: 'Photographic evidence' });
          if (verCnt >= 3) awards.push({ reason_code: 'consistent_contributor', points_awarded: 10, reason: 'Consistent verified contributor bonus' });

          for (const aw of awards) {
            if (existingCodes.has(aw.reason_code)) continue;
            store.contributions.push({
              id: store.contributions.length + 1,
              contributor_id: contrib.id,
              trip_id: trip.id,
              ...aw,
              created_at: trip.updated_at,
            });
            pointsNow += aw.points_awarded;
          }
        }
      }
      saveStore(store);
      sendJson(res, 200, { trip, points_awarded: pointsNow });
      return true;
    }

    if (p === '/api/v1/admin/community/dataset/stats' && req.method === 'GET') {
      sendJson(res, 200, buildCoverageStats(store));
      return true;
    }

    if (p === '/api/v1/admin/community/dataset/export' && req.method === 'POST') {
      const consentedIds = new Set(store.users.filter(u => u.consent_ml_training).map(u => u.id));
      const records = store.trips.filter(t => !t.is_deleted && t.verification_status === 'verified' && consentedIds.has(t.contributor_id));
      sendJson(res, 200, {
        export_version: `community_export_${records.length}`,
        verified_ml_consented_count: records.length,
        dataset_summary: buildCoverageStats(store),
        records,
      });
      return true;
    }
  }

  return false;
}

module.exports = { handleCommunityRequest };
