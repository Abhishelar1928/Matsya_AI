import { ArrowRight } from 'lucide-react';
import { href } from '../../lib/router';

export function HeroSection({ onLearnMore }: { onLearnMore: () => void }) {
  return (
    <section className="matsya-hero" aria-label="MatsyaAI Hero">
      {/* Subtle pale coastal contour motif */}
      <svg
        viewBox="0 0 1440 520"
        preserveAspectRatio="none"
        aria-hidden
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
          opacity: 0.45,
        }}
      >
        <path d="M-40 390 C 320 330, 740 460, 1480 350" stroke="#CFE3F4" strokeWidth="1.2" fill="none" />
        <path d="M-40 435 C 360 375, 810 495, 1480 405" stroke="#49B8D5" strokeOpacity="0.28" strokeWidth="1" strokeDasharray="5 5" fill="none" />
      </svg>

      <div className="matsya-container matsya-hero-grid">
        <div className="matsya-hero-anim">
          <div className="matsya-eyebrow">MARINE INTELLIGENCE | MAHARASHTRA, INDIA</div>
          <h1 className="matsya-h1">
            Understanding the Ocean, Empowering Smarter Fishing.
          </h1>
          <p className="matsya-lead" style={{ marginTop: 18 }}>
            MatsyaAI combines satellite oceanographic data, geospatial analysis and artificial intelligence to identify potential fishing zones, understand marine conditions and support safer fishing decisions.
          </p>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 28 }}>
            <a className="matsya-btn-primary" href={href('overview')}>
              Explore Platform <ArrowRight size={15} aria-hidden />
            </a>
            <button type="button" className="matsya-btn-secondary" onClick={onLearnMore}>
              Learn More
            </button>
          </div>
        </div>

        <div className="matsya-hero-anim" style={{ animationDelay: '120ms' }}>
          <div className="matsya-hero-media">
            <img
              src="/images/hero-arabian-sea.webp"
              alt="Arabian Sea and Maharashtra Konkan coastline aerial view"
              className="matsya-hero-img"
            />
            <div
              style={{
                padding: '12px 16px',
                background: '#FFFFFF',
                borderTop: '1px solid #DCE8F2',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                fontSize: 12,
                color: '#64748B',
              }}
            >
              <span>Arabian Sea · Maharashtra Shelf</span>
              <span style={{ fontFamily: 'var(--m-font-mono)', color: '#1976B9', fontWeight: 600 }}>
                15.6°N – 20.1°N
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
