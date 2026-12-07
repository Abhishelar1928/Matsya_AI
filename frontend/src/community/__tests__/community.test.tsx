// @ts-nocheck
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { CellDetail } from '../../map/MarineMap';
import { MAHARASHTRA_SPECIES } from '../../expedition/services/speciesCatalogue';
import * as communityApi from '../communityApi';
import * as communityDb from '../communityDb';
import { syncCommunityOutbox } from '../communitySync';
import type { CommunityTripPayload, QueuedCommunitySubmission } from '../types';
import type { CellPrediction, CommunityAggregatedCell, MapSummaryResponse } from '../../types/map';

const samplePayload: CommunityTripPayload = {
  client_submission_id: 'sub-uuid-0001',
  trip_date: '2026-12-01',
  departure_location: 'Ratnagiri - Mirkarwada',
  fishing_latitude: 16.92,
  fishing_longitude: 73.12,
  gps_source: 'gps',
  fishing_duration_hours: 4,
  fishing_method: 'gillnet',
  boat_category: 'motorized_small',
  is_zero_catch: true,
  catches: [],
};

describe('Community species & zero-catch support', () => {
  it('supports bilingual EN and Marathi search across Maharashtra species', () => {
    const pomfret = MAHARASHTRA_SPECIES.filter(
      (s) => s.en.toLowerCase().includes('pomfret') || s.mr.includes('पापलेट'),
    );
    expect(pomfret.length).toBeGreaterThanOrEqual(2);
    const marathiHit = MAHARASHTRA_SPECIES.filter((s) => s.mr.includes('बोंबील'));
    expect(marathiHit[0].id).toBe('bombay_duck');
  });
});

describe('Community offline queue sync reliability', () => {
  let outboxState: QueuedCommunitySubmission[] = [];

  beforeEach(() => {
    outboxState = [
      {
        client_submission_id: 'sub-uuid-0001',
        status: 'queued',
        retry_count: 0,
        last_error: null,
        created_at: '2026-12-01T08:00:00Z',
        payload: samplePayload,
        photos: [
          { name: 'p1.jpg', type: 'image/jpeg', blob: new Blob(['img1'], { type: 'image/jpeg' }) },
          { name: 'p2.jpg', type: 'image/jpeg', blob: new Blob(['img2'], { type: 'image/jpeg' }) },
        ],
      },
    ];
    vi.restoreAllMocks();
    vi.spyOn(communityApi, 'getAuthToken').mockReturnValue('mock-token');
    vi.spyOn(communityApi, 'setAuthToken').mockImplementation(() => {});
    vi.spyOn(communityDb, 'listOutboxSubmissions').mockImplementation(async () =>
      outboxState.map((item) => ({ ...item, photos: item.photos.map((p) => ({ ...p })) })),
    );
    vi.spyOn(communityDb, 'updateOutboxItem').mockImplementation(async (item) => {
      outboxState = outboxState.map((x) => (x.client_submission_id === item.client_submission_id ? item : x));
    });
  });

  it('skips already-uploaded photos after partial failure and marks synced on retry', async () => {
    const submitSpy = vi.spyOn(communityApi, 'submitCommunityTrip').mockResolvedValue({
      trip: { id: 'server-trip-1' } as any,
      deduplicated: false,
    });
    const mediaSpy = vi
      .spyOn(communityApi, 'uploadCommunityTripMedia')
      .mockResolvedValueOnce({ media: { id: 'm1' } as any })
      .mockRejectedValueOnce(new Error('Upload interrupted'))
      .mockResolvedValueOnce({ media: { id: 'm2' } as any });

    const firstTry = await syncCommunityOutbox();
    expect(firstTry.failed).toBe(1);
    expect(outboxState[0].status).toBe('failed');
    expect(outboxState[0].retry_count).toBe(1);
    expect(outboxState[0].photos[0].uploaded).toBe(true);
    expect(outboxState[0].photos[1].uploaded).toBeUndefined();

    // Retry should NOT re-upload p1.jpg!
    const secondTry = await syncCommunityOutbox();
    expect(secondTry.synced).toBe(1);
    expect(secondTry.remaining).toBe(0);
    expect(submitSpy).toHaveBeenCalledTimes(2);
    expect(mediaSpy).toHaveBeenCalledTimes(3); // p1 once, p2 fail, p2 success
    expect(outboxState[0].status).toBe('synced');
  });

  it('pauses with authRequired=true on 401 expired token without losing queued trip or burning retries', async () => {
    vi.spyOn(communityApi, 'submitCommunityTrip').mockRejectedValueOnce(
      new communityApi.ApiRequestError('Token expired', 401),
    );
    const res = await syncCommunityOutbox();
    expect(res.authRequired).toBe(true);
    expect(res.failed).toBe(0);
    expect(outboxState[0].status).toBe('queued');
    expect(outboxState[0].retry_count).toBe(0);
  });
});

describe('Privacy-aware Community layer in MarineMap CellDetail', () => {
  it('displays coarsened aggregated band & month clearly separated from AI & safety', () => {
    const cell: CellPrediction = {
      grid_cell_id: 'cell_16.75_73.00_0.25',
      latitude: 16.875,
      longitude: 73.125,
      distance_to_coast_km: 18.0,
      is_coastal: true,
      predicted_apparent_fishing_probability: 0.145,
      predicted_apparent_fishing_binary: 1,
      historical_baseline_probability: 0.0459,
      relative_activity_lift: 3.16,
      prediction_label: 'High predicted apparent fishing activity',
      target_interpretation: 'next-calendar-day apparent fishing activity (>1.0 fishing hours)',
      decision_threshold: 0.12,
      model_version: 'Phase4_SpatioOcean_v1',
      prediction_mode: 'seasonal_climatology',
      prediction_timestamp: '2026-12-01T00:00:00Z',
      data_freshness_status: 'STALE',
      disclaimer: 'Disclaimer',
      current_wave_height_m: 1.0,
      current_wind_speed_kmh: 15.0,
      safety_status: 'NO_WARNING_DATA',
      safety_override: false,
      habitat_suitability_score: 0.72,
    };
    const communityCell: CommunityAggregatedCell = {
      grid_cell_id: 'cell_16.75_73.00_0.25',
      latitude: 16.875,
      longitude: 73.125,
      observation_band: '5-9',
      mean_cpue_kg_per_hour: 12,
      top_species: ['Silver Pomfret', 'Indian Mackerel'],
      confidence: 'moderate',
      latest_observation_month: '2026-11',
      source_label: 'Fisherman-Reported (Aggregated)',
    };
    const summary: MapSummaryResponse = {
      metadata: {
        application: 'MatsyaAI',
        model_version: 'Phase4_SpatioOcean_v1',
        prediction_timestamp: '2026-12-01T00:00:00Z',
        target_interpretation: '',
        data_freshness_status: 'STALE',
        demo_mode: false,
        disclaimer: '',
      },
      marine_safety: { overall_status: 'NO_WARNING_DATA', message: '', independent_of_ml: true, authority: 'IMD' },
      predictions: [cell],
      pfz_advisory: { status: 'LIVE', advisory_date: null, validity_date: null, count: 0, locations: [], source: 'INCOIS' },
      landing_centres: [],
    };

    render(<CellDetail cell={cell} data={summary} mr={false} myLoc={null} communityCell={communityCell} />);
    expect(screen.getByText('Fisherman-Reported (Aggregated)')).toBeInTheDocument();
    expect(screen.getByText(/5-9 verified trips/i)).toBeInTheDocument();
    expect(screen.getByText(/12 kg\/h/)).toBeInTheDocument();
    expect(screen.getByText(/2026-11/)).toBeInTheDocument();
  });
});
