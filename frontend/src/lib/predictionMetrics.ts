/**
 * Helpers for interpreting calibrated daily fishing probability, relative
 * activity lift vs historical baseline, and Stage-1 habitat suitability.
 */

import type { CellPrediction, MapMetadata } from '../types/map';

/** Validated 2023 empirical daily baseline (>1.0 hr GFW activity) used only when legacy snapshots omit baseline fields. */
export const HISTORICAL_BASELINE_FALLBACK = 0.0459;

export type ActivityTier = 'high' | 'moderate' | 'low' | 'minimal';

export function getBaselineProbability(
  cell?: Pick<CellPrediction, 'historical_baseline_probability'> | null,
  metadata?: Pick<MapMetadata, 'historical_baseline_probability'> | null,
): number {
  const cVal = cell?.historical_baseline_probability;
  if (typeof cVal === 'number' && Number.isFinite(cVal) && cVal > 0) return cVal;
  const mVal = metadata?.historical_baseline_probability;
  if (typeof mVal === 'number' && Number.isFinite(mVal) && mVal > 0) return mVal;
  return HISTORICAL_BASELINE_FALLBACK;
}

export function getRelativeActivityLift(
  cell: Pick<CellPrediction, 'predicted_apparent_fishing_probability' | 'historical_baseline_probability' | 'relative_activity_lift'>,
  metadata?: Pick<MapMetadata, 'historical_baseline_probability'> | null,
): number {
  if (typeof cell.relative_activity_lift === 'number' && Number.isFinite(cell.relative_activity_lift)) {
    return cell.relative_activity_lift;
  }
  const baseline = getBaselineProbability(cell, metadata);
  return Number((cell.predicted_apparent_fishing_probability / baseline).toFixed(2));
}

export function formatRelativeLift(lift: number, mr = false): string {
  const formatted = lift.toFixed(1);
  return mr ? `${formatted}× आधारभूत` : `${formatted}× baseline`;
}

export function formatPredictionMode(mode: string | null | undefined, mr = false): string {
  if (mode === 'seasonal_climatology') {
    return mr ? 'हंगामी संदर्भ (Seasonal Climatology)' : 'Seasonal Climatology';
  }
  return mr ? 'दैनिक संचलन (Daily Operational)' : 'Daily Operational';
}

export function formatDataSourceLabel(mode: string | null | undefined, mr = false): string {
  if (mode === 'seasonal_climatology') {
    return mr ? 'ऐतिहासिक AIS + सागरी डेटा' : 'Historical AIS + Oceanographic Data';
  }
  return mr ? 'अलीकडील AIS + सागरी डेटा' : 'Live AIS + Oceanographic Data';
}

export function activityTier(
  cell: Pick<CellPrediction, 'predicted_apparent_fishing_probability' | 'predicted_apparent_fishing_binary' | 'decision_threshold'>,
): ActivityTier {
  const p = cell.predicted_apparent_fishing_probability;
  const thr = cell.decision_threshold || 0.23;
  if (cell.predicted_apparent_fishing_binary === 1 || p >= thr) return 'high';
  if (p >= thr * 0.55) return 'moderate';
  if (p >= Math.min(0.05, thr * 0.25)) return 'low';
  return 'minimal';
}
