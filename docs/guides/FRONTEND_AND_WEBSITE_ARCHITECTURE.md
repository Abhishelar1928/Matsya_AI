# 16. React 19 Frontend & Public Editorial Website Architecture

> **Root Directory:** `frontend/`  
> **Core Stack:** React `19.2.8` · TypeScript `~6.0.2` · Vite `8.2.2` · Leaflet `1.9.4` · Protomaps `5.1.0` · PMTiles `4.5.0` · `idb` `8.0.4` · `lucide-react` `1.73.0` · `vite-plugin-pwa` `2.0.0` · Vitest `5.0.1` · Oxlint `1.79.0`

---

## 16.1 Application Routing & Top-Level Experience

The MatsyaAI frontend serves **two cohesive experiences** from a single SPA (`frontend/src/App.tsx`, `frontend/src/lib/router.ts`):

1. **Minimalist Full-Screen Landing Hero (`HomePage.tsx`):**
   - Deep Arabian Sea `#061624` viewport with looping background video slot (`/videos/homepage-bg.mp4`) and graceful automatic fallback to `hero-arabian-sea.webp` + animated HTML5 canvas fish school (`UnderwaterFishCanvas.tsx`, contained mode).
   - Subtle radial readability scrim, geometric uppercase **`MATSYA`** (white) + **`AI`** (`#49B8D5` cyan) wordmark (`Orbitron` / `--font-nasa`), and a single primary **`ENTER PLATFORM →`** call to action linking directly into `overview`.
2. **Marine Decision-Support Platform (`AppShell.tsx`):**
   - Persistent topbar with MatsyaAI mark, active view breadcrumb, live freshness/safety status indicator (`FreshnessHUD.tsx`), and language toggle (`EN` / `मराठी` via `frontend/src/i18n/en.ts`, `mr.ts`, and `lib/lang.tsx`).
   - Responsive sidebar / bottom navigation connecting all operational modules (`Overview`, `MapPage`, `FishingZones`, `Navigation`, `Weather`, `Districts`, `Safety`, `Community`, and `ExpeditionMode`).

---

## 16.2 Public Editorial Website (`frontend/src/website/`)

Alongside the minimal `HomePage.tsx`, the repository includes a modular 9-section editorial website (`PublicWebsite.tsx` + `website.css`) showcasing the engineering and scientific story of MatsyaAI:

| Section Component | Visual & Informational Scope |
|---|---|
| `WebsiteNav.tsx` | Sticky header with `MatsyaLogo.tsx` emblem and smooth section jump links |
| `HeroSection.tsx` | Eyebrow (`MARINE INTELLIGENCE \| MAHARASHTRA, INDIA`), hero headline, dual CTAs, Arabian Sea shelf aerial visual (`15.6°N – 20.1°N`) |
| `IntroSection.tsx` | Problem statement & Maharashtra coastal context |
| `PlatformCapabilities.tsx` | Core capabilities across ML forecast, SafetyGate, Offline Expedition, and ESP32 hardware |
| `HowItWorks.tsx` | Step-by-step data-to-decision workflow |
| `TechnologySection.tsx` | Stack overview (FastAPI, PostGIS, XGBoost, React, ESP32) |
| `MaharashtraCoastMap.tsx` | Interactive coastal coverage illustration |
| `ImpactMetrics.tsx` | Key verified project metrics |
| `AboutSection.tsx` | Engineering background & scientific ethics disclaimer |
| `FinalCtaSection.tsx` | Entry CTA with `/images/deep-sea-cta.webp` |
| `WebsiteFooter.tsx` | Links, GitHub repository reference, and contact modal trigger |

### Optimized Static Media (`frontend/public/images/`)
- `hero-arabian-sea.webp` (`80,812 B`)
- `fishing-vessel-dawn.webp` (`140,360 B`)
- `ocean-satellite-eddies.webp` (`117,792 B`)
- `deep-sea-cta.webp` (`63,272 B`)

### Reusable Website Graphics & Hooks
- **`MatsyaLogo.tsx`:** Clean geometric SVG icon (twin wave paths + accent circle) paired with `MATSYAAI` / `Marine Intelligence` typography. This exact visual identity is mirrored natively on the ESP32 chartplotter's `MSCR_HOME` boot screen (`Chapter 17`).
- **`UnderwaterFishCanvas.tsx`:** Lightweight procedural canvas rendering swimming marine silhouettes and ambient depth motion (supports both full-viewport and `contained` hero modes).
- **`useReveal.ts`:** Intersection-observer reveal animation hook.

---

## 16.3 Operational Dashboard & Map Modules

| Module | File Path | Core Capabilities |
|---|---|---|
| **Overview** | `pages/Overview.tsx` | Independent SafetyGate banner, live/stale KPI summary, district wave/wind cards, Phase 4 highlights |
| **Interactive Marine Map** | `pages/MapPage.tsx`, `map/MarineMap.tsx` | Leaflet map rendering 97 Phase 4 `0.25°` activity cells, INCOIS PFZ markers, landing centres, GEBCO contours, Malvan MPA, ocean currents, SST/Chl-a rasters, and k-anonymous community cell aggregates |
| **Fishing Zones** | `pages/FishingZones.tsx` | Ranked cell list with probability vs. habitat suitability separation and non-catch disclaimer (`lib/predictionMetrics.ts`) |
| **Navigation** | `pages/Navigation.tsx` | Bearing, distance, and heading aids |
| **Weather** | `pages/Weather.tsx` | Open-Meteo marine wave height, period, swell, and 10 m wind displays |
| **Districts** | `pages/Districts.tsx` | Coastal district breakdown (`Palghar`, `Thane`, `Mumbai`, `Raigad`, `Ratnagiri`, `Sindhudurg`) |
| **Safety** | `pages/Safety.tsx` | Dedicated SafetyGate page independent of ML probability |
| **Community** | `pages/Community.tsx` | Hosts auth, bilingual `TripSubmissionWizard`, offline sync queue, and `AdminVerificationPanel` |
| **API Client** | `services/api.ts` | Typed fetch wrappers backed by Vite `/api` proxy → `VITE_BACKEND_URL` (`http://localhost:8000`) |
| **State & Formatting** | `lib/data.tsx`, `lib/preferences.tsx`, `lib/format.ts`, `lib/status.ts`, `lib/districts.ts` | Shared polling context, unit/theme preferences, freshness status badges, numeric formatting |

---

## 16.4 Frontend Build, Lint & Test Scripts

| Command | Tool | Purpose |
|---|---|---|
| `npm run dev` | `vite` (`v8.2.2`) | Dev server on `0.0.0.0:5173` (auto-switches to **HTTPS** when `frontend/certs/server.crt` & `server.key` exist; proxies `/api` to `localhost:8000`) |
| `npm run build` | `tsc -b && vite build` | Type-check and emit production bundle + Workbox SW into `frontend/dist/` |
| `npm run lint` | `oxlint` | Fast static lint |
| `npm run test` | `vitest run --environment jsdom` | Unit & component test suite (`App.test.tsx`, `community.test.tsx`, `predictionInterpretability.test.tsx`, and 6 Expedition engine suites) |
| `npm run preview` | `vite preview` | Local preview of production build |
