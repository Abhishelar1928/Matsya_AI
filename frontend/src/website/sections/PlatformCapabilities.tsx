import { ArrowRight, CloudSun, Compass, Fish, Map as MapIcon } from 'lucide-react';
import { href } from '../../lib/router';
import { useReveal } from '../hooks/useReveal';

function FeatureGraphic({ kind }: { kind: 'zones' | 'maps' | 'weather' | 'safety' }) {
  if (kind === 'zones') {
    return (
      <div className="matsya-feature-media">
        <img
          src="/images/ocean-satellite-eddies.webp"
          alt="Satellite ocean eddy and frontal zone visualization"
          loading="lazy"
          style={{ height: 190, objectFit: 'cover' }}
        />
      </div>
    );
  }
  if (kind === 'maps') {
    return (
      <div className="matsya-feature-media" style={{ padding: 14 }}>
        <svg viewBox="0 0 360 170" style={{ height: 162 }} role="img" aria-label="Interactive 0.25-degree prediction grid and bathymetry preview">
          <rect width="360" height="170" rx="4" fill="#E3F1FB" />
          <path d="M250 0 C235 55, 255 110, 290 170 L360 170 L360 0 Z" fill="#EFECE3" stroke="#9AA8B5" />
          <path d="M188 0 C176 58, 198 115, 232 170" stroke="#1976B9" strokeOpacity="0.45" strokeDasharray="4 4" fill="none" />
          <path d="M135 0 C128 62, 152 120, 188 170" stroke="#49B8D5" strokeWidth="1.2" fill="none" />
          <rect x="130" y="54" width="38" height="32" fill="#1976B9" fillOpacity="0.58" stroke="#1976B9" />
          <rect x="168" y="54" width="38" height="32" fill="#49B8D5" fillOpacity="0.48" stroke="#1976B9" />
          <rect x="130" y="86" width="38" height="32" fill="#49B8D5" fillOpacity="0.42" stroke="#1976B9" />
          <rect x="168" y="86" width="38" height="32" fill="#1976B9" fillOpacity="0.62" stroke="#1976B9" />
          <circle cx="222" cy="72" r="5" fill="#0F8A66" stroke="#FFFFFF" strokeWidth="1.5" />
          <circle cx="242" cy="112" r="5" fill="#0F8A66" stroke="#FFFFFF" strokeWidth="1.5" />
        </svg>
      </div>
    );
  }
  if (kind === 'weather') {
    return (
      <div className="matsya-feature-media" style={{ padding: 14 }}>
        <svg viewBox="0 0 360 170" style={{ height: 162 }} role="img" aria-label="Coastal wave height and current trend visualization">
          <rect width="360" height="170" rx="4" fill="#FFFFFF" />
          <line x1="28" y1="138" x2="338" y2="138" stroke="#DCE8F2" />
          <line x1="28" y1="36" x2="338" y2="36" stroke="#EEF5FB" strokeDasharray="3 3" />
          <line x1="28" y1="86" x2="338" y2="86" stroke="#EEF5FB" strokeDasharray="3 3" />
          <path d="M28 112 C90 95, 130 58, 195 72 C245 84, 290 52, 338 64" stroke="#1976B9" strokeWidth="2.4" fill="none" />
          <path d="M28 124 C95 112, 145 96, 200 105 C258 114, 298 92, 338 96" stroke="#49B8D5" strokeWidth="2" fill="none" />
          <text x="32" y="24" fill="#64748B" fontSize="10" fontFamily="monospace">OPEN-METEO · SWELL &amp; WIND SERIES</text>
        </svg>
      </div>
    );
  }
  return (
    <div className="matsya-feature-media" style={{ padding: 16, background: '#FFFFFF' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 12px', borderRadius: 6, background: '#ECFDF3', border: '1px solid #ABEFC6' }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: '#067647' }}>SafetyGate · Independent Check</span>
          <span style={{ fontSize: 11, fontFamily: 'monospace', color: '#067647' }}>IMD / INCOIS</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
          <div style={{ padding: 10, borderRadius: 6, background: '#F0F7FC', border: '1px solid #DCE8F2' }}>
            <div style={{ fontSize: 10, color: '#64748B', fontFamily: 'monospace' }}>GPS LOCK &amp; BEARING</div>
            <div style={{ fontSize: 14, fontWeight: 700, color: '#17324D', marginTop: 2 }}>Harbor Return</div>
          </div>
          <div style={{ padding: 10, borderRadius: 6, background: '#F0F7FC', border: '1px solid #DCE8F2' }}>
            <div style={{ fontSize: 10, color: '#64748B', fontFamily: 'monospace' }}>OFFLINE CACHE</div>
            <div style={{ fontSize: 14, fontWeight: 700, color: '#1976B9', marginTop: 2 }}>PWA / ESP32</div>
          </div>
        </div>
      </div>
    </div>
  );
}

const FEATURES = [
  {
    icon: Fish,
    kind: 'zones' as const,
    title: 'Fishing Zones',
    desc: 'AI-based identification of potentially suitable fishing locations using oceanographic parameters, historical vessel activity, and spatial context.',
    route: 'zones' as const,
    cta: 'Open Fishing Zones',
  },
  {
    icon: MapIcon,
    kind: 'maps' as const,
    title: 'Marine Maps',
    desc: 'Interactive Leaflet maps displaying Maharashtra coastal geography, GEBCO bathymetry contours, INCOIS PFZ markers, and prediction grid layers.',
    route: 'map' as const,
    cta: 'Open Marine Map',
  },
  {
    icon: CloudSun,
    kind: 'weather' as const,
    title: 'Weather & Conditions',
    desc: 'Hourly marine weather, sea surface temperature, wind speed, significant wave height, swell period, and surface ocean currents by district.',
    route: 'weather' as const,
    cta: 'Check Conditions',
  },
  {
    icon: Compass,
    kind: 'safety' as const,
    title: 'Safety & Navigation',
    desc: 'Independent pre-departure marine risk status, GPS waypoint navigation, drift estimation, and offline safety tools for coastal trips.',
    route: 'safety' as const,
    cta: 'View Safety & Nav',
  },
];

export function PlatformCapabilities() {
  const [revRef, revClass] = useReveal();

  return (
    <section id="platform" className="matsya-bg-white matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div style={{ maxWidth: 660, marginBottom: 40 }}>
          <div className="matsya-eyebrow">PLATFORM FEATURES</div>
          <h2 className="matsya-h2">Core Tools Built for Coastal Decision Support</h2>
          <p className="matsya-lead" style={{ marginTop: 12 }}>
            Each module in the MatsyaAI web application translates environmental feeds into structured geospatial views.
          </p>
        </div>

        <div className="matsya-grid-2">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="matsya-card">
                <FeatureGraphic kind={f.kind} />
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                  <div className="matsya-icon-box" style={{ width: 34, height: 34 }}>
                    <Icon size={17} aria-hidden />
                  </div>
                  <h3 className="matsya-h3">{f.title}</h3>
                </div>
                <p style={{ fontSize: 14, color: '#64748B', margin: '0 0 18px', lineHeight: 1.65 }}>
                  {f.desc}
                </p>
                <a
                  href={href(f.route)}
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 14, fontWeight: 600, color: '#1976B9' }}
                >
                  {f.cta} <ArrowRight size={14} aria-hidden />
                </a>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
