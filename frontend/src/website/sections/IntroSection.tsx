import { Compass, Radar, Satellite, ShieldCheck } from 'lucide-react';
import { useReveal } from '../hooks/useReveal';

const HIGHLIGHTS = [
  {
    icon: Radar,
    title: 'AI-Powered Fishing Zone Prediction',
    desc: 'Identifies potentially suitable offshore grid cells from historical vessel activity patterns and ocean habitat cues.',
  },
  {
    icon: Satellite,
    title: 'Satellite-Based Ocean Monitoring',
    desc: 'Integrates satellite sea surface temperature gradients and ocean chlorophyll observations along the Konkan coast.',
  },
  {
    icon: Compass,
    title: 'Marine Environmental Analysis',
    desc: 'Brings bathymetry, surface currents, wind gusts, and wave forecasts into one coherent coastal interface.',
  },
  {
    icon: ShieldCheck,
    title: 'Coastal Safety Awareness',
    desc: 'Displays official IMD and INCOIS warnings independently of ML models so crews see clear pre-departure status.',
  },
];

export function IntroSection() {
  const [revRef, revClass] = useReveal();

  return (
    <section id="introduction" className="matsya-bg-blue matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div style={{ maxWidth: 680, marginBottom: 40 }}>
          <div className="matsya-eyebrow">INTRODUCTION</div>
          <h2 className="matsya-h2">Bringing Ocean Intelligence Closer to Everyone.</h2>
          <p className="matsya-lead" style={{ marginTop: 14 }}>
            Scientific marine data is often scattered across technical portals. MatsyaAI unifies oceanographic datasets, coastal forecasts, and spatial predictions into an accessible web platform built for Maharashtra&apos;s coastal districts.
          </p>
        </div>

        <div className="matsya-grid-4">
          {HIGHLIGHTS.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="matsya-card">
                <div className="matsya-icon-box" style={{ marginBottom: 14 }}>
                  <Icon size={20} aria-hidden />
                </div>
                <h3 className="matsya-h3" style={{ fontSize: 16, marginBottom: 8 }}>{item.title}</h3>
                <p style={{ fontSize: 14, color: '#64748B', margin: 0, lineHeight: 1.6 }}>{item.desc}</p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
