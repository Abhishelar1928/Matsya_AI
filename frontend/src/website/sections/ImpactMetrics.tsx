import { useCountUp, useReveal } from '../hooks/useReveal';

function StatCard({ num, suffix = '', label, detail }: { num: number; suffix?: string; label: string; detail: string }) {
  const [cntRef, cntClass, display] = useCountUp(num, 0);
  return (
    <div ref={cntRef} className={`matsya-card ${cntClass}`}>
      <div style={{ fontFamily: 'var(--m-font-display)', fontSize: '2.2rem', fontWeight: 800, color: '#1976B9', lineHeight: 1.1, fontVariantNumeric: 'tabular-nums' }}>
        {display}{suffix}
      </div>
      <div style={{ fontWeight: 700, fontSize: 15, color: '#17324D', marginTop: 8 }}>{label}</div>
      <p style={{ fontSize: 13, color: '#64748B', margin: '6px 0 0', lineHeight: 1.55 }}>{detail}</p>
    </div>
  );
}

export function ImpactMetrics() {
  const [revRef, revClass] = useReveal();

  return (
    <section id="impact" className="matsya-bg-white matsya-pad">
      <div ref={revRef} className={`matsya-container ${revClass}`}>
        <div style={{ maxWidth: 680, marginBottom: 40 }}>
          <div className="matsya-eyebrow">PROJECT SCOPE</div>
          <h2 className="matsya-h2">Making Marine Data More Accessible</h2>
          <p className="matsya-lead" style={{ marginTop: 12 }}>
            Verified dataset coverage and model scope from the current MatsyaAI Phase 4 engineering implementation.
          </p>
        </div>

        <div className="matsya-grid-3">
          <StatCard
            num={97}
            label="Analyzed Offshore Grid Cells"
            detail="0.25° spatial cells along the Maharashtra shelf covered by the Phase 4 prediction grid."
          />
          <StatCard
            num={5}
            label="Primary Coastal Districts"
            detail="Palghar, Mumbai, Raigad, Ratnagiri, and Sindhudurg coastal zones with dedicated district forecasts."
          />
          <StatCard
            num={50}
            label="Spatio-Oceanographic Features"
            detail="Environmental and historical fleet parameters combining 32 habitat features into Stage 2 inference."
          />
          <StatCard
            num={175764}
            label="Historical Samples (2020–2024)"
            detail="Multi-year sequence partitioned chronologically for training, validation, and held-out evaluation."
          />
          <div className="matsya-card">
            <div style={{ fontFamily: 'var(--m-font-display)', fontSize: '2.2rem', fontWeight: 800, color: '#1976B9', lineHeight: 1.1 }}>
              4-State
            </div>
            <div style={{ fontWeight: 700, fontSize: 15, color: '#17324D', marginTop: 8 }}>Independent SafetyGate</div>
            <p style={{ fontSize: 13, color: '#64748B', margin: '6px 0 0', lineHeight: 1.55 }}>
              Official IMD and INCOIS hazard warnings remain strictly separated from machine learning predictions.
            </p>
          </div>
          <div className="matsya-card">
            <div style={{ fontFamily: 'var(--m-font-display)', fontSize: '2.2rem', fontWeight: 800, color: '#1976B9', lineHeight: 1.1 }}>
              Offline
            </div>
            <div style={{ fontWeight: 700, fontSize: 15, color: '#17324D', marginTop: 8 }}>Field &amp; Expedition Support</div>
            <p style={{ fontSize: 13, color: '#64748B', margin: '6px 0 0', lineHeight: 1.55 }}>
              IndexedDB voyage persistence, service-worker caching, and companion ESP32 hardware prototype support.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
