/** Global user preferences: selected Maharashtra district, display units & colour theme. */

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { District } from './districts';

export type DistrictFilter = 'all' | District;
export type UnitSystem = 'metric' | 'nautical';
export type Theme = 'light' | 'dark';

const THEME_KEY = 'matsya.theme'; // also read by the inline script in index.html

/** Light is the default even on dark-mode devices: it reads better in sunlight. */
function savedTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export const DISTRICT_COORDS: Record<District, { lat: number; lon: number; zoom: number }> = {
  Palghar: { lat: 19.81, lon: 72.75, zoom: 9 },
  Thane: { lat: 19.27, lon: 72.79, zoom: 9 },
  Mumbai: { lat: 18.96, lon: 72.83, zoom: 9 },
  Raigad: { lat: 18.62, lon: 72.82, zoom: 9 },
  Ratnagiri: { lat: 17.35, lon: 73.15, zoom: 8 },
  Sindhudurg: { lat: 16.06, lon: 73.47, zoom: 9 },
};

interface PreferencesValue {
  district: DistrictFilter;
  setDistrict: (d: DistrictFilter) => void;
  units: UnitSystem;
  setUnits: (u: UnitSystem) => void;
  theme: Theme;
  setTheme: (t: Theme) => void;
}

const PreferencesContext = createContext<PreferencesValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [district, setDistrict] = useState<DistrictFilter>('all');
  const [units, setUnits] = useState<UnitSystem>('metric');
  const [theme, setTheme] = useState<Theme>(savedTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#07101B' : '#0B2A4A');
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      // Storage blocked: the theme still applies for this visit.
    }
  }, [theme]);

  const value = useMemo<PreferencesValue>(
    () => ({ district, setDistrict, units, setUnits, theme, setTheme }),
    [district, units, theme],
  );

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences(): PreferencesValue {
  const ctx = useContext(PreferencesContext);
  if (!ctx) throw new Error('usePreferences must be used inside <PreferencesProvider>');
  return ctx;
}
