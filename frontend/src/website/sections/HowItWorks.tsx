import { ArrowRight } from 'lucide-react';
import { useReveal } from '../hooks/useReveal';

const STAGES = [
  {
    step: '01',
    title: 'Data Collection',
    desc: 'Satellite sea surface temperature, chlorophyll-a, GEBCO bathymetry, INCOIS PFZ advisories, Open-Meteo marine forecasts, and historical AIS fishing effort.',
  },
  {
    step: '02',
    title: 'Data Processing',
    desc: 'Aligning environmental layers onto the 0.25° Maharashtra grid, engineering thermal fronts, chlorophyll lags, slope gradients, and spatial neighborhoods.',
  },
  {
    step: '03',
    title: 'AI Prediction',
    desc: 'Two-stage XGBoost inference with chronological out-of-fold validation and Platt probability calibration to identify potential fishing zones.',
  },
  {
    step: '04',
    title: 'Visualization',
    desc: 'Presenting calibrated probability maps, district sea forecasts, and independent SafetyGate advisories inside an interactive interface.',
  },
];

export function HowItWorks() {
  const [revRef, revClass] = useReveal();

  return (
    <section className="matsya-bg-blue matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div style={{ maxWidth: 660, marginBottom: 40 }}>
          <div className="matsya-eyebrow">PIPELINE</div>
          <h2 className="matsya-h2">How MatsyaAI Works</h2>
          <p className="matsya-lead" style={{ marginTop: 12 }}>
            From raw satellite and forecast observations to structured coastal visualizations in four reproducible stages.
          </p>
        </div>

        <div className="matsya-flow-grid">
          {STAGES.map((st, idx) => (
            <div key={st.step} className="matsya-flow-step">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <span style={{ fontFamily: 'var(--m-font-mono)', fontSize: 12, fontWeight: 700, color: '#1976B9', background: '#F0F7FC', padding: '4px 9px', borderRadius: 4, border: '1px solid #DCE8F2' }}>
                  STAGE {st.step}
                </span>
                {idx < STAGES.length - 1 && (
                  <ArrowRight size={16} color="#49B8D5" aria-hidden />
                )}
              </div>
              <h3 className="matsya-h3" style={{ fontSize: 17, marginBottom: 8 }}>{st.title}</h3>
              <p style={{ fontSize: 14, color: '#64748B', margin: 0, lineHeight: 1.6 }}>{st.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
