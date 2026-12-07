import { CheckCircle2 } from 'lucide-react';
import { useReveal } from '../hooks/useReveal';

const OBJECTIVES = [
  'Supporting small-scale and commercial fishing communities with clearer pre-departure context.',
  'Making oceanographic and satellite information accessible in English and Marathi.',
  'Applying interpretable, calibrated AI techniques to historical marine activity analysis.',
  'Encouraging informed, fuel-conscious, and safety-first coastal operations.',
];

export function AboutSection() {
  const [revRef, revClass] = useReveal();

  return (
    <section id="about" className="matsya-bg-blue matsya-pad">
      <div ref={revRef} className={`matsya-container matsya-grid-2 ${revClass}`}>
        <div style={{ borderRadius: 8, overflow: 'hidden', border: '1px solid #DCE8F2', background: '#FFFFFF' }}>
          <img
            src="/images/fishing-vessel-dawn.webp"
            alt="Traditional Indian coastal fishing vessel on the Arabian Sea at dawn"
            loading="lazy"
            style={{ width: '100%', height: 340, objectFit: 'cover', display: 'block' }}
          />
        </div>

        <div>
          <div className="matsya-eyebrow">ABOUT MATSYAAI</div>
          <h2 className="matsya-h2">Engineering Research for Safer, Informed Coastal Navigation</h2>
          <p className="matsya-lead" style={{ marginTop: 14 }}>
            MatsyaAI began as an applied marine engineering project focused on bridging the gap between open earth-observation datasets and practical day-to-day fishing awareness along Maharashtra&apos;s coast.
          </p>

          <ul style={{ listStyle: 'none', padding: 0, margin: '20px 0', display: 'flex', flexDirection: 'column', gap: 10 }}>
            {OBJECTIVES.map((obj) => (
              <li key={obj} style={{ display: 'flex', alignItems: 'flex-start', gap: 10, fontSize: 14, color: '#17324D' }}>
                <CheckCircle2 size={17} color="#1976B9" style={{ marginTop: 3, flexShrink: 0 }} aria-hidden />
                <span>{obj}</span>
              </li>
            ))}
          </ul>

          <p style={{ fontSize: 12, color: '#64748B', padding: '12px 14px', background: '#FFFFFF', border: '1px solid #DCE8F2', borderRadius: 6, margin: 0 }}>
            Academic Decision-Support Note: Model predictions represent probable fleet fishing activity based on historical patterns and habitat indicators—not guaranteed catch or safe sea conditions.
          </p>
        </div>
      </div>
    </section>
  );
}
