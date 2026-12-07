import { ArrowRight } from 'lucide-react';
import { href } from '../../lib/router';
import { useReveal } from '../hooks/useReveal';

export function FinalCtaSection() {
  const [revRef, revClass] = useReveal();

  return (
    <section className="matsya-bg-white matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div
          style={{
            background: '#F0F7FC',
            border: '1px solid #CFE3F4',
            borderRadius: 10,
            padding: 'clamp(36px, 5vw, 58px) 28px',
            textAlign: 'center',
          }}
        >
          <div className="matsya-eyebrow" style={{ justifyContent: 'center' }}>GET STARTED</div>
          <h2 className="matsya-h2" style={{ maxWidth: 620, margin: '0 auto' }}>
            Explore the Ocean with MatsyaAI.
          </h2>
          <p className="matsya-lead" style={{ margin: '14px auto 28px', textAlign: 'center' }}>
            Discover a clearer way to inspect marine conditions, official PFZ advisories, and spatial fishing zone maps across Maharashtra.
          </p>
          <a className="matsya-btn-primary" href={href('overview')}>
            Explore MatsyaAI Platform <ArrowRight size={15} aria-hidden />
          </a>
        </div>
      </div>
    </section>
  );
}
