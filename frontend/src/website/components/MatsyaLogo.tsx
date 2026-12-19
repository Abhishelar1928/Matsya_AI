/** Clean geometric MatsyaAI marine intelligence emblem + wordmark. The wordmark inherits the surrounding text colour. */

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
          fill="#FFFFFF"
          stroke="#A9CCE6"
          strokeWidth="1"
        />
        <path
          d="M6 21C10.5 14.5 16.5 13 22 16C25 17.6 27.6 15.6 30 13"
          stroke="#1769AA"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
        <path
          d="M7 25C12.5 21 18.5 21 24 23.5C26.5 24.6 28.4 23.8 30 22.5"
          stroke="#0F8A7E"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="19.5" cy="14.5" r="2.2" fill="#0B2A4A" />
      </svg>
      <span style={{ fontWeight: 700, fontSize: Math.round(size * 0.6), lineHeight: 1.1 }}>MatsyaAI</span>
    </span>
  );
}
