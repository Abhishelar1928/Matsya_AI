/** Minimal full-screen video homepage displaying MatsyaAI name. */

import { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { href } from '../lib/router';
import { UnderwaterFishCanvas } from '../website/components/UnderwaterFishCanvas';

export function HomePage() {
  const [videoMissing, setVideoMissing] = useState(false);

  return (
    <div
      style={{
        position: 'relative',
        minHeight: '100vh',
        width: '100%',
        overflow: 'hidden',
        background: '#061624',
        display: 'grid',
        placeItems: 'center',
      }}
    >
      {!videoMissing ? (
        <video
          autoPlay
          loop
          muted
          playsInline
          poster="/images/hero-arabian-sea.webp"
          onError={() => setVideoMissing(true)}
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            objectFit: 'cover',
          }}
        >
          <source src="/videos/homepage-bg.mp4" type="video/mp4" />
        </video>
      ) : (
        <>
          <img
            src="/images/hero-arabian-sea.webp"
            alt="Arabian Sea coastline"
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              opacity: 0.72,
            }}
          />
          <UnderwaterFishCanvas contained />
        </>
      )}

      {/* Subtle dark readability scrim */}
      <div
        aria-hidden
        style={{
          position: 'absolute',
          inset: 0,
          background:
            'radial-gradient(circle at center, rgba(6, 22, 36, 0.34) 0%, rgba(6, 22, 36, 0.62) 100%)',
        }}
      />

      {/* Centered MatsyaAI title + entry link */}
      <main
        style={{
          position: 'relative',
          zIndex: 2,
          textAlign: 'center',
          padding: '24px',
        }}
      >
        <h1
          style={{
            fontFamily: "var(--font-nasa, 'Orbitron', sans-serif)",
            fontSize: 'clamp(2.8rem, 7.8vw, 5.4rem)',
            fontWeight: 800,
            letterSpacing: '0.08em',
            lineHeight: 1.08,
            color: '#FFFFFF',
            textShadow: '0 6px 28px rgba(4, 15, 26, 0.45)',
            margin: 0,
            textTransform: 'uppercase',
          }}
        >
          MATSYA<span style={{ color: '#49B8D5' }}>AI</span>
        </h1>

        <div style={{ marginTop: 28 }}>
          <a
            href={href('overview')}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 8,
              padding: '12px 24px',
              borderRadius: 6,
              border: '1px solid rgba(179, 212, 238, 0.55)',
              background: 'rgba(15, 43, 70, 0.44)',
              color: '#F4F9FE',
              fontFamily: "var(--font-nasa, 'Orbitron', sans-serif)",
              fontSize: 12,
              letterSpacing: '0.1em',
              fontWeight: 700,
              textTransform: 'uppercase',
              textDecoration: 'none',
            }}
          >
            Enter Platform <ArrowRight size={15} aria-hidden />
          </a>
        </div>
      </main>
    </div>
  );
}
