/** Clean geometric MatsyaAI marine intelligence emblem + NASA-styled wordmark. */

interface LogoProps {
  size?: number;
}

export function MatsyaLogo({ size = 34 }: LogoProps) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden
      >
        <rect
          x="1"
          y="1"
          width="34"
          height="34"
          rx="6"
          fill="#EDF6FD"
          stroke="#1976B9"
          strokeOpacity="0.38"
          strokeWidth="1.2"
        />
        <path
          d="M6 21C10.5 14.5 16.5 13 22 16C25 17.6 27.6 15.6 30 13"
          stroke="#1976B9"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
        <path
          d="M7 25C12.5 21 18.5 21 24 23.5C26.5 24.6 28.4 23.8 30 22.5"
          stroke="#3CB4D8"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="19.5" cy="14.5" r="2.2" fill="#0F2B46" />
      </svg>
      <span style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.08 }}>
        <span
          style={{
            fontFamily: "var(--font-nasa, 'Orbitron', sans-serif)",
            fontWeight: 800,
            fontSize: 16,
            letterSpacing: '0.05em',
            color: '#0F2B46',
          }}
        >
          MATSYA<span style={{ color: '#1976B9' }}>AI</span>
        </span>
        <span
          style={{
            fontFamily: "var(--font-mono, 'Share Tech Mono', monospace)",
            fontSize: 9,
            letterSpacing: '0.16em',
            textTransform: 'uppercase',
            color: '#5C7690',
            marginTop: 2,
          }}
        >
          Marine Intelligence
        </span>
      </span>
    </span>
  );
}
