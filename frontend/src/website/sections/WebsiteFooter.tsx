import { href } from '../../lib/router';
import { MatsyaLogo } from '../components/MatsyaLogo';

interface FooterProps {
  onNavigateSection: (id: string) => void;
  onOpenContact: () => void;
}

export function WebsiteFooter({ onNavigateSection, onOpenContact }: FooterProps) {
  return (
    <footer className="matsya-footer">
      <div className="matsya-container">
        <div className="matsya-footer-grid">
          <div>
            <MatsyaLogo />
            <p style={{ marginTop: 14, maxWidth: 310, fontSize: 13, lineHeight: 1.65 }}>
              A marine intelligence engineering project integrating satellite ocean datasets, geospatial mapping, and ML fishing zone analysis for the Maharashtra coast.
            </p>
          </div>

          <div>
            <h4>Navigation</h4>
            <ul>
              <li><button type="button" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Home</button></li>
              <li><button type="button" onClick={() => onNavigateSection('platform')}>Platform Features</button></li>
              <li><button type="button" onClick={() => onNavigateSection('region')}>Maharashtra Region</button></li>
              <li><button type="button" onClick={() => onNavigateSection('about')}>About Project</button></li>
              <li><a href={href('overview')}>Explore Platform</a></li>
            </ul>
          </div>

          <div>
            <h4>Technology</h4>
            <ul>
              <li><button type="button" onClick={() => onNavigateSection('technology')}>Python &amp; XGBoost</button></li>
              <li><button type="button" onClick={() => onNavigateSection('technology')}>FastAPI Backend</button></li>
              <li><button type="button" onClick={() => onNavigateSection('technology')}>React &amp; Leaflet GIS</button></li>
              <li><button type="button" onClick={() => onNavigateSection('technology')}>PostgreSQL / PostGIS</button></li>
            </ul>
          </div>

          <div>
            <h4>Data &amp; Contact</h4>
            <ul>
              <li><button type="button" onClick={() => onNavigateSection('sources')}>INCOIS &amp; IMD Feeds</button></li>
              <li><button type="button" onClick={() => onNavigateSection('sources')}>NOAA / NASA / GEBCO</button></li>
              <li><button type="button" onClick={() => onNavigateSection('sources')}>Open-Meteo Marine</button></li>
              <li><button type="button" onClick={onOpenContact}>Project Contact</button></li>
              <li><a href="https://github.com/Abhishelar1928/Matsya_AI" target="_blank" rel="noreferrer">GitHub Source</a></li>
            </ul>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12, paddingTop: 22, fontSize: 12 }}>
          <span>© 2026 MatsyaAI Engineering Project · Maharashtra, India.</span>
          <span>Decision support only · Not for primary maritime navigation.</span>
        </div>
      </div>
    </footer>
  );
}
