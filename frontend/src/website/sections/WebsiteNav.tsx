import { useEffect, useState } from 'react';
import { ArrowRight, Menu, X } from 'lucide-react';
import { href } from '../../lib/router';
import { MatsyaLogo } from '../components/MatsyaLogo';

interface NavProps {
  onNavigateSection: (id: string) => void;
}

const LINKS: [string, string][] = [
  ['Home', 'top'],
  ['Platform', 'platform'],
  ['Technology', 'technology'],
  ['Our Region', 'region'],
  ['About', 'about'],
];

export function WebsiteNav({ onNavigateSection }: NavProps) {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const jump = (id: string) => {
    setMobileOpen(false);
    if (id === 'top') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    onNavigateSection(id);
  };

  return (
    <>
      <header className={`matsya-nav${scrolled ? ' scrolled' : ''}`}>
        <div className="matsya-container matsya-nav-inner">
          <a href="#/" style={{ textDecoration: 'none' }} aria-label="MatsyaAI Home">
            <MatsyaLogo />
          </a>

          <nav className="matsya-nav-links" aria-label="Primary">
            {LINKS.map(([label, id]) => (
              <button key={id} type="button" className="matsya-nav-link" onClick={() => jump(id)}>
                {label}
              </button>
            ))}
          </nav>

          <a className="matsya-btn-primary matsya-nav-cta-desktop" href={href('overview')} style={{ padding: '9px 18px' }}>
            Explore Platform <ArrowRight size={14} aria-hidden />
          </a>

          <button
            type="button"
            className="matsya-nav-mobile-btn"
            onClick={() => setMobileOpen((o) => !o)}
            aria-expanded={mobileOpen}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          >
            {mobileOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </header>

      {mobileOpen && (
        <div className="matsya-mobile-drawer" role="dialog" aria-label="Mobile Navigation">
          {LINKS.map(([label, id]) => (
            <button key={id} type="button" className="matsya-nav-link" style={{ fontSize: 17, textAlign: 'left' }} onClick={() => jump(id)}>
              {label}
            </button>
          ))}
          <a
            className="matsya-btn-primary"
            href={href('overview')}
            onClick={() => setMobileOpen(false)}
            style={{ marginTop: 10 }}
          >
            Explore Platform <ArrowRight size={15} aria-hidden />
          </a>
        </div>
      )}
    </>
  );
}
