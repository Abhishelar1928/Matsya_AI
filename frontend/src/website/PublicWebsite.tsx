import { useState, type FormEvent } from 'react';
import { X } from 'lucide-react';
import './website.css';
import { UnderwaterFishCanvas } from './components/UnderwaterFishCanvas';
import { WebsiteNav } from './sections/WebsiteNav';
import { HeroSection } from './sections/HeroSection';
import { IntroSection } from './sections/IntroSection';
import { PlatformCapabilities } from './sections/PlatformCapabilities';
import { HowItWorks } from './sections/HowItWorks';
import { TechnologySection } from './sections/TechnologySection';
import { MaharashtraCoastMap } from './sections/MaharashtraCoastMap';
import { ImpactMetrics } from './sections/ImpactMetrics';
import { AboutSection } from './sections/AboutSection';
import { FinalCtaSection } from './sections/FinalCtaSection';
import { WebsiteFooter } from './sections/WebsiteFooter';

export function PublicWebsite() {
  const [contactOpen, setContactOpen] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const scrollToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setSubmitted(true);
  };

  return (
    <div className="matsya-site">
      <UnderwaterFishCanvas />
      <WebsiteNav onNavigateSection={scrollToSection} />

      <main style={{ position: 'relative', zIndex: 1 }}>
        <HeroSection onLearnMore={() => scrollToSection('introduction')} />
        <IntroSection />
        <PlatformCapabilities />
        <HowItWorks />
        <TechnologySection />
        <MaharashtraCoastMap />
        <ImpactMetrics />
        <AboutSection />
        <FinalCtaSection />
      </main>

      <div style={{ position: 'relative', zIndex: 1 }}>
        <WebsiteFooter
          onNavigateSection={scrollToSection}
          onOpenContact={() => { setSubmitted(false); setContactOpen(true); }}
        />
      </div>

      {contactOpen && (
        <div className="matsya-modal-backdrop" role="dialog" aria-modal="true" onClick={() => setContactOpen(false)}>
          <div className="matsya-modal" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h3 className="matsya-h3">Project Contact — MatsyaAI</h3>
              <button
                type="button"
                onClick={() => setContactOpen(false)}
                aria-label="Close contact dialog"
                style={{ background: 'none', border: 0, color: '#64748B', cursor: 'pointer', padding: 4 }}
              >
                <X size={18} />
              </button>
            </div>

            {submitted ? (
              <div style={{ padding: '12px 0' }}>
                <p style={{ color: '#1976B9', fontWeight: 600 }}>Message noted.</p>
                <p style={{ fontSize: 14, color: '#64748B', marginTop: 8 }}>
                  Thank you for your interest in the MatsyaAI engineering project. Full codebase and documentation are available on{' '}
                  <a href="https://github.com/Abhishelar1928/Matsya_AI" target="_blank" rel="noreferrer" style={{ color: '#1976B9' }}>GitHub</a>.
                </p>
              </div>
            ) : (
              <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <p style={{ fontSize: 13, color: '#64748B', margin: 0 }}>
                  Questions about dataset pipelines, Phase 4 ML modeling, or Maharashtra coastal coverage? Send a note below.
                </p>
                <input className="matsya-input" required placeholder="Your name or institution" aria-label="Name" />
                <input className="matsya-input" type="email" required placeholder="Email address" aria-label="Email" />
                <textarea className="matsya-input" rows={4} required placeholder="Your message" aria-label="Message" />
                <button type="submit" className="matsya-btn-primary">Send Message</button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
