// @ts-nocheck
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { CellDetail } from '../MarineMap';
import {
  HISTORICAL_BASELINE_FALLBACK,
  activityTier,
  formatPredictionMode,
  formatRelativeLift,
  getBaselineProbability,
  getRelativeActivityLift,
} from '../../lib/predictionMetrics';
import type { CellPrediction, MapSummaryResponse } from '../../types/map';

const seasonalCell: CellPrediction = {
  grid_cell_id: 'cell_15.50_72.75_0.25',
  latitude: 15.625,
  longitude: 72.875,
  distance_to_coast_km: 69.47,
  is_coastal: false,
  predicted_apparent_fishing_probability: 0.1581,
  predicted_apparent_fishing_binary: 1,
  historical_baseline_probability: 0.0459,
  relative_activity_lift: 3.44,
  prediction_label: 'High predicted apparent fishing activity',
  target_interpretation: 'next-calendar-day apparent fishing activity (>1.0 fishing hours)',
  decision_threshold: 0.12,
  model_version: 'Phase4_SpatioOcean_v1',
  calibration_method: 'platt_seasonal',
  prediction_mode: 'seasonal_climatology',
  seasonal_anchor_date: '2024-11-25',
  prediction_timestamp: '2026-11-25T21:37:48+00:00',
  data_freshness_status: 'STALE',
  disclaimer: 'Disclaimer',
  current_wave_height_m: 0.8,
  current_wind_speed_kmh: 18.0,
  safety_status: 'NO_WARNING_DATA',
  safety_override: false,
  habitat_suitability_score: 0.76,
};

const baseSummary: MapSummaryResponse = {
  metadata: {
    application: 'MatsyaAI Maharashtra',
    model_version: 'Phase4_SpatioOcean_v1',
    calibration_method: 'platt_seasonal',
    decision_threshold: 0.12,
    historical_baseline_probability: 0.0459,
    prediction_mode: 'seasonal_climatology',
    seasonal_anchor_date: '2024-11-25',
    prediction_timestamp: '2026-11-25T21:37:48+00:00',
    target_interpretation: 'next-calendar-day apparent fishing activity (>1.0 fishing hours)',
    data_freshness_status: 'STALE',
    demo_mode: false,
    disclaimer: 'Disclaimer',
  },
  marine_safety: {
    overall_status: 'NO_WARNING_DATA',
    message: 'No warning feed',
    independent_of_ml: true,
    authority: 'IMD',
  },
  predictions: [seasonalCell],
  pfz_advisory: {
    status: 'LIVE',
    advisory_date: null,
    validity_date: null,
    count: 0,
    locations: [],
    source: 'INCOIS',
  },
  landing_centres: [
    { id: 'malvan', name: 'Sindhudurg - Malvan', district: 'Sindhudurg', latitude: 16.06, longitude: 73.46 },
  ],
  source_freshness: {},
  prediction_provenance: {
    overall_data_status: 'STALE',
    prediction_timestamp: '2026-11-25T21:37:48+00:00',
    sources: {},
  },
};

describe('predictionMetrics interpretability helpers', () => {
  it('computes relative activity lift with explicit baseline and fallback', () => {
    expect(getBaselineProbability(seasonalCell, baseSummary.metadata)).toBeCloseTo(0.0459, 4);
    expect(getRelativeActivityLift(seasonalCell, baseSummary.metadata)).toBeCloseTo(3.44, 2);
    expect(formatRelativeLift(3.44)).toBe('3.4× baseline');

    // Backward-compatible fallback for legacy snapshots omitting baseline/lift
    const legacyCell = { ...seasonalCell, historical_baseline_probability: undefined, relative_activity_lift: undefined };
    expect(getBaselineProbability(legacyCell, undefined)).toBeCloseTo(HISTORICAL_BASELINE_FALLBACK, 4);
    expect(getRelativeActivityLift(legacyCell, undefined)).toBeCloseTo(Number((0.1581 / HISTORICAL_BASELINE_FALLBACK).toFixed(2)), 2);
  });

  it('distinguishes seasonal climatology (0.12) and daily operational (0.23) activity tiers', () => {
    expect(formatPredictionMode('seasonal_climatology')).toBe('Seasonal Climatology');
    expect(formatPredictionMode('daily_operational')).toBe('Daily Operational');

    expect(activityTier(seasonalCell)).toBe('high');
    expect(activityTier({
      predicted_apparent_fishing_probability: 0.08,
      predicted_apparent_fishing_binary: 0,
      decision_threshold: 0.12,
    })).toBe('moderate');
    expect(activityTier({
      predicted_apparent_fishing_probability: 0.16,
      predicted_apparent_fishing_binary: 0,
      decision_threshold: 0.23,
    })).toBe('moderate');
  });
});

describe('CellDetail probability interpretability', () => {
  it('renders Fishing Probability, Relative Activity, and Habitat Suitability separately', () => {
    render(<CellDetail cell={seasonalCell} data={baseSummary} mr={false} myLoc={null} />);

    expect(screen.getByText('Fishing Probability')).toBeInTheDocument();
    expect(screen.getByText('15.8%')).toBeInTheDocument();
    expect(screen.getByText('Relative Activity')).toBeInTheDocument();
    expect(screen.getByText('3.4× baseline')).toBeInTheDocument();
    expect(screen.getByText('Habitat Suitability')).toBeInTheDocument();
    expect(screen.getByText('76%')).toBeInTheDocument();
    expect(screen.getByText(/not fishing probability/i)).toBeInTheDocument();

    expect(screen.getByText('Seasonal Climatology')).toBeInTheDocument();
    expect(screen.getByText('Historical AIS + Oceanographic Data')).toBeInTheDocument();
    expect(screen.getByText(/Marine safety \(independent of AI\)/i)).toBeInTheDocument();
  });
});
