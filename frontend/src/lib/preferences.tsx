/** Global user preferences: selected Maharashtra district & display units. */

import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';
import type { District } from './districts';

export type DistrictFilter = 'all' | District;
export type UnitSystem = 'metric' | 'nautical';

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
}

const PreferencesContext = createContext<PreferencesValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [district, setDistrict] = useState<DistrictFilter>('all');
  const [units, setUnits] = useState<UnitSystem>('metric');

  const value = useMemo<PreferencesValue>(
    () => ({ district, setDistrict, units, setUnits }),
    [district, units],
  );

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences(): PreferencesValue {
  const ctx = useContext(PreferencesContext);
  if (!ctx) throw new Error('usePreferences must be used inside <PreferencesProvider>');
  return ctx;
}
