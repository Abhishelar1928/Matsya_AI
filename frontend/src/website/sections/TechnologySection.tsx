import { Code2, Cpu, Database, Globe, Layers, MapPin, Satellite, Server } from 'lucide-react';
import { useReveal } from '../hooks/useReveal';

const TECH_STACK = [
  { icon: Code2, name: 'Python', role: 'Data pipelines, feature engineering & scientific evaluation' },
  { icon: Cpu, name: 'XGBoost', role: 'Two-stage gradient-boosted spatio-oceanographic modeling' },
  { icon: Server, name: 'FastAPI', role: 'REST endpoints serving predictions, forecasts & safety status' },
  { icon: Layers, name: 'React', role: 'Responsive TypeScript frontend in English and Marathi' },
  { icon: MapPin, name: 'Leaflet', role: 'Interactive bathymetric, grid & PFZ geospatial mapping' },
  { icon: Database, name: 'PostgreSQL', role: 'Structured persistence for marine zones and advisories' },
  { icon: Globe, name: 'PostGIS', role: 'Geospatial indexing and coastal distance queries' },
  { icon: Satellite, name: 'Satellite & Ocean Datasets', role: 'NOAA OISST, VIIRS Chl-a, GEBCO, Open-Meteo & INCOIS' },
];

export function TechnologySection() {
  const [revRef, revClass] = useReveal();

  return (
    <section id="technology" className="matsya-bg-white matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div style={{ maxWidth: 680, marginBottom: 40 }}>
          <div className="matsya-eyebrow">ARCHITECTURE</div>
          <h2 className="matsya-h2">Built Using Science and Technology</h2>
          <p className="matsya-lead" style={{ marginTop: 12 }}>
            Designed with open-source machine learning, geospatial databases, and public earth-observation feeds.
          </p>
        </div>

        <div className="matsya-grid-4">
          {TECH_STACK.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.name} className="matsya-card" style={{ padding: 20 }}>
                <div className="matsya-icon-box" style={{ marginBottom: 12 }}>
                  <Icon size={19} aria-hidden />
                </div>
                <h3 className="matsya-h3" style={{ fontSize: 16, marginBottom: 6 }}>{item.name}</h3>
                <p style={{ fontSize: 13, color: '#64748B', margin: 0, lineHeight: 1.55 }}>{item.role}</p>
              </div>
            );
          })}
        </div>

        <div
          id="sources"
          style={{
            marginTop: 28,
            padding: '18px 22px',
            background: '#F0F7FC',
            border: '1px solid #DCE8F2',
            borderRadius: 8,
            fontSize: 13,
            color: '#475569',
          }}
        >
          <strong style={{ color: '#17324D' }}>Data Sources Transparency:</strong> Uses publicly available datasets from INCOIS (PFZ advisories), IMD (coastal warnings), NOAA OISST / NASA VIIRS ocean color, GEBCO bathymetry, Open-Meteo Marine forecasts, and historical Global Fishing Watch (GFW) effort records (2020–2024). Integration of public datasets does not imply official institutional partnership.
        </div>
      </div>
    </section>
  );
}
