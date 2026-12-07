import { useEffect, useRef } from 'react';

interface FishAgent {
  x: number;
  y: number;
  vx: number;
  vy: number;
  baseSpeed: number;
  size: number;
  phase: number;
  tailFreq: number;
  layer: 0 | 1 | 2;
  color: string;
  alpha: number;
}

interface Bubble {
  x: number;
  y: number;
  r: number;
  speed: number;
  wobble: number;
}

function seedFish(width: number, height: number, count: number): FishAgent[] {
  const palette: [0 | 1 | 2, string, number, number][] = [
    [0, '#49B8D5', 0.22, 11],
    [1, '#1976B9', 0.24, 15],
    [2, '#17324D', 0.16, 20],
  ];
  const fish: FishAgent[] = [];
  for (let i = 0; i < count; i++) {
    const tierIdx = i % 7 < 3 ? 0 : i % 7 < 6 ? 1 : 2;
    const [layer, color, alpha, baseSize] = palette[tierIdx];
    const dir = i % 3 === 0 ? -1 : 1;
    const speed = (0.32 + layer * 0.18 + (i % 4) * 0.06) * dir;
    fish.push({
      x: (i * 151) % Math.max(1, width),
      y: 16 + ((i * 47) % Math.max(40, height - 32)),
      vx: speed,
      vy: Math.sin(i) * 0.09,
      baseSpeed: Math.abs(speed),
      size: baseSize + (i % 3) * 1.8,
      phase: i * 0.85,
      tailFreq: 0.1 + (i % 3) * 0.025,
      layer,
      color,
      alpha,
    });
  }
  return fish;
}

function seedBubbles(width: number, height: number, count: number): Bubble[] {
  const list: Bubble[] = [];
  for (let i = 0; i < count; i++) {
    list.push({
      x: (i * 179) % Math.max(1, width),
      y: (i * 67) % Math.max(1, height),
      r: 1.3 + (i % 3) * 0.7,
      speed: 0.28 + (i % 4) * 0.12,
      wobble: i * 0.7,
    });
  }
  return list;
}

function drawFish(ctx: CanvasRenderingContext2D, f: FishAgent) {
  const angle = Math.atan2(f.vy, f.vx);
  const tailSwing = Math.sin(f.phase) * (f.size * 0.24);
  const L = f.size;

  ctx.save();
  ctx.translate(f.x, f.y);
  ctx.rotate(angle);
  ctx.globalAlpha = f.alpha;
  ctx.fillStyle = f.color;

  ctx.beginPath();
  ctx.moveTo(L * 0.62, 0);
  ctx.quadraticCurveTo(L * 0.22, -L * 0.32, -L * 0.38, -L * 0.07);
  ctx.lineTo(-L * 0.74, -L * 0.28 + tailSwing * 0.7);
  ctx.quadraticCurveTo(-L * 0.56, tailSwing * 0.2, -L * 0.74, L * 0.28 + tailSwing * 0.7);
  ctx.lineTo(-L * 0.38, L * 0.07);
  ctx.quadraticCurveTo(L * 0.22, L * 0.32, L * 0.62, 0);
  ctx.closePath();
  ctx.fill();

  ctx.beginPath();
  ctx.moveTo(L * 0.12, -L * 0.21);
  ctx.quadraticCurveTo(-L * 0.06, -L * 0.42, -L * 0.24, -L * 0.14);
  ctx.closePath();
  ctx.fill();

  ctx.restore();
}

export function UnderwaterFishCanvas({ contained = false }: { contained?: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const parent = contained ? canvas.parentElement : null;
    let w = contained ? parent?.clientWidth || 800 : window.innerWidth;
    let h = contained ? parent?.clientHeight || 120 : window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      w = contained ? parent?.clientWidth || 800 : window.innerWidth;
      h = contained ? parent?.clientHeight || 120 : window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(w * dpr));
      canvas.height = Math.max(1, Math.floor(h * dpr));
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const fish = seedFish(w, h, contained ? 14 : 26);
    const bubbles = seedBubbles(w, h, contained ? 10 : 20);
    const pointer = { x: -9999, y: -9999 };
    let t = 0;
    let raf = 0;

    const onMouseMove = (e: MouseEvent) => {
      if (contained) {
        const rect = canvas.getBoundingClientRect();
        pointer.x = e.clientX - rect.left;
        pointer.y = e.clientY - rect.top;
      } else {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
      }
    };
    const onMouseLeave = () => {
      pointer.x = -9999;
      pointer.y = -9999;
    };

    const renderFrame = (animate: boolean) => {
      ctx.clearRect(0, 0, w, h);

      for (let i = 0; i < bubbles.length; i++) {
        const b = bubbles[i];
        if (animate) {
          b.y -= b.speed;
          b.wobble += 0.03;
          if (b.y < -10) {
            b.y = h + 10;
            b.x = (b.x + 137) % Math.max(1, w);
          }
        }
        const bx = b.x + Math.sin(b.wobble) * 4;
        ctx.beginPath();
        ctx.arc(bx, b.y, b.r, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(25, 118, 185, 0.22)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      for (let i = 0; i < fish.length; i++) {
        const f = fish[i];
        if (animate) {
          f.vy += Math.sin(t * 0.015 + i * 0.7) * 0.0025;
          const dx = f.x - pointer.x;
          const dy = f.y - pointer.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 90 && dist > 1) {
            const push = (1 - dist / 90) * 0.07;
            f.vx += (dx / dist) * push;
            f.vy += (dy / dist) * push;
          }

          const spd = Math.hypot(f.vx, f.vy) || 0.01;
          const blend = f.baseSpeed * 0.04 + spd * 0.96;
          f.vx = (f.vx / spd) * blend;
          f.vy = Math.max(-0.45, Math.min(0.45, (f.vy / spd) * blend));

          f.x += f.vx;
          f.y += f.vy;
          f.phase += f.tailFreq * (0.8 + spd * 0.6);

          const margin = f.size + 24;
          if (f.x > w + margin) f.x = -margin;
          if (f.x < -margin) f.x = w + margin;
          if (f.y > h - 14) f.vy -= 0.025;
          if (f.y < 14) f.vy += 0.025;
        }
        drawFish(ctx, f);
      }
      t += 1;
    };

    const tick = () => {
      if (!document.hidden) renderFrame(true);
      raf = requestAnimationFrame(tick);
    };

    let ro: ResizeObserver | null = null;
    if (contained && parent && typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(resize);
      ro.observe(parent);
    } else {
      window.addEventListener('resize', resize);
    }

    window.addEventListener('mousemove', onMouseMove, { passive: true });
    window.addEventListener('mouseleave', onMouseLeave);

    if (reducedMotion) {
      renderFrame(false);
    } else {
      raf = requestAnimationFrame(tick);
    }

    return () => {
      cancelAnimationFrame(raf);
      ro?.disconnect();
      window.removeEventListener('resize', resize);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseleave', onMouseLeave);
    };
  }, [contained]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: contained ? 'absolute' : 'fixed',
        inset: 0,
        zIndex: 0,
        pointerEvents: 'none',
      }}
    />
  );
}
