import { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { useData, conditionsAt } from '../../lib/data';
import { href } from '../../lib/router';
import { useReveal } from '../hooks/useReveal';

interface CoastalDistrictInfo {
  id: 'Palghar' | 'Mumbai' | 'Raigad' | 'Ratnagiri' | 'Sindhudurg';
  lat: number;
  lon: number;
  centres: string;
  summaryNote: string;
  poly: string;
  labelX: number;
  labelY: number;
}

const COAST_DISTRICTS: CoastalDistrictInfo[] = [
  {
    id: 'Palghar',
    lat: 19.81,
    lon: 72.75,
    centres: 'Satpati · Arnala',
    summaryNote: 'Northern Maharashtra coastal shelf with tidal shoals near Satpati and Dahanu.',
    poly: '190,22 252,22 254,108 202,108 188,68',
    labelX: 204,
    labelY: 66,
  },
  {
    id: 'Mumbai',
    lat: 18.96,
    lon: 72.83,
    centres: 'Sassoon Dock · Versova',
    summaryNote: 'Major landing hubs adjacent to productive nearshore upwelling waters.',
    poly: '202,108 254,108 256,162 206,162 198,136',
    labelX: 208,
    labelY: 138,
  },
  {
    id: 'Raigad',
    lat: 18.62,
    lon: 72.82,
    centres: 'Alibaug · Murud · Srivardhan',
    summaryNote: 'Konkan bays and estuarine coastal fronts extending off Alibaug and Kundalika.',
    poly: '206,162 272,162 284,252 224,252 212,188',
    labelX: 222,
    labelY: 208,
  },
  {
    id: 'Ratnagiri',
    lat: 17.68,
    lon: 73.26,
    centres: 'Harnai · Mirkarwada · Jaigad',
    summaryNote: 'Mid-Konkan shelf break with recurring offshore fronts near Dabhol and Ratnagiri.',
    poly: '224,252 302,252 326,368 258,368 236,304',
    labelX: 248,
    labelY: 312,
  },
  {
    id: 'Sindhudurg',
    lat: 16.06,
    lon: 73.47,
    centres: 'Devgad · Malvan',
    summaryNote: 'Southern Konkan plateau bordering the Malvan Marine Sanctuary and outer slope.',
    poly: '258,368 338,368 352,462 292,462 274,412',
    labelX: 274,
    labelY: 416,
  },
];

export function MaharashtraCoastMap() {
  const { forecast, summary } = useData();
  const [revRef, revClass] = useReveal();
  const [selected, setSelected] = useState<CoastalDistrictInfo['id']>('Raigad');

  const active = COAST_DISTRICTS.find((d) => d.id === selected) ?? COAST_DISTRICTS[2];
  const cond = conditionsAt(forecast, active.id);
  const pfzNear = (summary?.pfz_advisory?.locations ?? []).filter(
    (p) => Math.abs(p.latitude - active.lat) < 0.75,
  ).length;

  return (
    <section id="region" className="matsya-bg-blue matsya-pad">
      <div ref={revRef} className={`matsya-container matsya-grid-2 ${revClass}`}>
        <div>
          <div className="matsya-eyebrow">OUR REGION</div>
          <h2 className="matsya-h2">Focused on Maharashtra&apos;s Coastline</h2>
          <p className="matsya-lead" style={{ marginTop: 12, marginBottom: 22 }}>
            Select any of Maharashtra&apos;s five primary coastal districts to inspect landing centres, sea state, and regional marine map focus.
          </p>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 20 }}>
            {COAST_DISTRICTS.map((d) => {
              const isSel = selected === d.id;
              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setSelected(d.id)}
                  style={{
                    padding: '8px 14px',
                    borderRadius: 6,
                    border: `1px solid ${isSel ? '#1976B9' : '#DCE8F2'}`,
                    background: isSel ? '#1976B9' : '#FFFFFF',
                    color: isSel ? '#FFFFFF' : '#17324D',
                    fontSize: 13,
                    fontWeight: 600,
                    cursor: 'pointer',
                    transition: 'all 250ms ease',
                  }}
                >
                  {d.id}
                </button>
              );
            })}
          </div>

          <div className="matsya-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 10 }}>
              <h3 className="matsya-h3">{active.id} Coastline</h3>
              <span style={{ fontFamily: 'var(--m-font-mono)', fontSize: 12, color: '#1976B9', fontWeight: 600 }}>
                {active.lat.toFixed(2)}°N, {active.lon.toFixed(2)}°E
              </span>
            </div>
            <p style={{ fontSize: 14, color: '#64748B', marginTop: 8 }}>{active.summaryNote}</p>

            <dl style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 14, marginTop: 16, fontSize: 13 }}>
              <div>
                <dt style={{ fontSize: 11, color: '#64748B', fontFamily: 'var(--m-font-mono)' }}>LANDING CENTRES</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600, color: '#17324D' }}>{active.centres}</dd>
              </div>
              <div>
                <dt style={{ fontSize: 11, color: '#64748B', fontFamily: 'var(--m-font-mono)' }}>MARINE CONDITIONS</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600, color: '#17324D' }}>
                  {cond?.wave != null ? `${cond.wave.toFixed(1)} m wave · ${cond.wind?.toFixed(0) ?? '--'} km/h` : 'Via Open-Meteo Forecast'}
                </dd>
              </div>
              <div>
                <dt style={{ fontSize: 11, color: '#64748B', fontFamily: 'var(--m-font-mono)' }}>INCOIS PFZ SECTOR</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600, color: '#1976B9' }}>
                  {summary ? `${pfzNear} local advisories` : 'Available in Marine Map'}
                </dd>
              </div>
              <div>
                <dt style={{ fontSize: 11, color: '#64748B', fontFamily: 'var(--m-font-mono)' }}>SPATIAL GRID</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600, color: '#17324D' }}>0.25° Offshore Cells</dd>
              </div>
            </dl>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 20 }}>
              <a className="matsya-btn-primary" href={href('map', { lat: active.lat, lon: active.lon })}>
                Explore District on Map <ArrowRight size={14} aria-hidden />
              </a>
              <a className="matsya-btn-secondary" href={href('districts')}>
                District Overview
              </a>
            </div>
          </div>
        </div>

        <div className="matsya-card" style={{ padding: 16 }}>
          <svg viewBox="0 0 380 485" style={{ width: '100%', maxHeight: 460, display: 'block', background: '#E5F2FB', borderRadius: 6 }} role="img" aria-label="Interactive coastal districts map of Maharashtra">
            <path d="M135 20 C130 135, 160 250, 198 355 C218 405, 232 440, 248 470" stroke="#49B8D5" strokeDasharray="4 4" fill="none" />
            <text x="36" y="210" fill="#1976B9" fontSize="11" letterSpacing="2" fontFamily="monospace" fontWeight="600">ARABIAN SEA</text>

            {COAST_DISTRICTS.map((d) => {
              const isSel = selected === d.id;
              return (
                <g
                  key={d.id}
                  onMouseEnter={() => setSelected(d.id)}
                  onClick={() => setSelected(d.id)}
                  style={{ cursor: 'pointer' }}
                >
                  <polygon
                    points={d.poly}
                    fill={isSel ? '#1976B9' : '#FFFFFF'}
                    fillOpacity={isSel ? 0.88 : 0.92}
                    stroke={isSel ? '#17324D' : '#94B8D4'}
                    strokeWidth={isSel ? 2 : 1.1}
                  />
                  <circle cx={d.labelX - 10} cy={d.labelY - 3} r={isSel ? 4.5 : 3} fill={isSel ? '#49B8D5' : '#1976B9'} />
                  <text x={d.labelX} y={d.labelY} fill={isSel ? '#FFFFFF' : '#17324D'} fontSize="11" fontWeight="700" fontFamily="Inter, sans-serif">
                    {d.id}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </div>
    </section>
  );
}
