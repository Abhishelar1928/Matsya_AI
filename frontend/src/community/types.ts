/**
 * MatsyaAI Maharashtra — Community Intelligence Network TypeScript types.
 */

export type CommunityRole = 'fisherman' | 'admin';
export type VerificationStatus = 'pending' | 'verified' | 'rejected' | 'flagged';
export type OperatingMode = 'BASELINE_MODE' | 'EXPERIMENTAL_MODE' | 'COMMUNITY_ENHANCED_MODE';

export interface CommunityUser {
  id: string;
  username: string;
  role: CommunityRole;
  display_name: string;
  home_district: string | null;
  preferred_language: 'en' | 'mr';
  consent_data_collection: boolean;
  consent_ml_training: boolean;
  consent_updated_at: string | null;
  reliability_score: number;
  created_at: string;
}

export interface CommunityProfileResponse {
  user: CommunityUser;
  stats: {
    total_submissions: number;
    verified_trips: number;
    pending_submissions: number;
    rejected_submissions: number;
    contribution_points: number;
  };
}

export interface CatchItemInput {
  species_id: string;
  quantity_kg: number;
  notes?: string | null;
}

export interface CatchItem extends CatchItemInput {
  id: number;
  species_english: string;
  species_marathi: string;
}

export interface TripObservationData {
  sea_condition?: string | null;
  water_appearance?: string | null;
  weather_condition?: string | null;
  wind_condition?: string | null;
  unusual_observations?: string | null;
  notes?: string | null;
}

export interface TripMediaItem {
  id: string;
  media_type: string;
  file_size_bytes: number;
  uploaded_at: string;
  url: string;
}

export interface VerificationLogEntry {
  id: number;
  reviewer_id: string;
  previous_status: VerificationStatus;
  new_status: VerificationStatus;
  verification_notes?: string | null;
  created_at: string;
}

export interface CommunityTripPayload {
  client_submission_id: string;
  trip_date: string;
  departure_location: string;
  departure_latitude?: number | null;
  departure_longitude?: number | null;
  fishing_latitude: number;
  fishing_longitude: number;
  gps_source: 'gps' | 'map_manual';
  gps_accuracy_m?: number | null;
  return_location?: string | null;
  departure_time?: string | null;
  return_time?: string | null;
  fishing_duration_hours: number;
  fishing_method: string;
  boat_category: string;
  is_zero_catch: boolean;
  catches: CatchItemInput[];
  observation?: TripObservationData | null;
  expected_version?: number | null;
  auto_env_context?: Record<string, unknown> | null;
}

export interface CommunityTrip {
  id: string;
  version?: number;
  client_submission_id: string;
  contributor_id: string;
  trip_date: string;
  departure_location: string;
  fishing_latitude: number;
  fishing_longitude: number;
  grid_cell_id: string;
  gps_source: 'gps' | 'map_manual';
  gps_accuracy_m?: number | null;
  return_location?: string | null;
  departure_time?: string | null;
  return_time?: string | null;
  fishing_duration_hours: number;
  fishing_method: string;
  boat_category: string;
  is_zero_catch: boolean;
  total_catch_kg: number;
  cpue_kg_per_hour?: number | null;
  verification_status: VerificationStatus;
  quality_score?: number | null;
  quality_flags?: string[];
  cross_validation?: {
    grid_cell_id: string;
    ais_activity_present: boolean;
    ais_absence_penalty: boolean;
    ais_note: string;
    nearby_verified_reports_35km: number;
    corroboration_status: string;
  };
  auto_env_context?: Record<string, unknown>;
  reported_at: string;
  created_at: string;
  updated_at: string;
  catches: CatchItem[];
  observation?: TripObservationData | null;
  media: TripMediaItem[];
  contributor?: {
    id: string;
    display_name: string;
    home_district: string | null;
    reliability_score: number;
    consent_ml_training: boolean;
  } | null;
  verification_logs?: VerificationLogEntry[];
}

export interface ContributionHistoryItem {
  id: number;
  trip_id: string | null;
  points_awarded: number;
  reason_code: string;
  reason: string;
  created_at: string;
}

export interface QueuedTripPhoto {
  name: string;
  type: string;
  blob: Blob;
  uploaded?: boolean;
}

export interface QueuedCommunitySubmission {
  client_submission_id: string;
  status: 'queued' | 'syncing' | 'synced' | 'failed';
  retry_count: number;
  last_error: string | null;
  created_at: string;
  payload: CommunityTripPayload;
  photos: QueuedTripPhoto[];
}

export interface CommunityCoverageStats {
  total_submitted: number;
  total_verified: number;
  total_pending: number;
  total_flagged: number;
  total_rejected: number;
  unique_contributors_total: number;
  unique_contributors_verified: number;
  spatial_coverage_cells: number;
  spatial_coverage_sufficient_cells: number;
  spatial_coverage_pct: number;
  insufficient_observation_cells: number;
  regional_distribution: Record<string, number>;
  monthly_distribution: Record<string, number>;
  zero_catch_ratio: number;
  contributor_concentration: {
    top1_share: number;
    top3_share: number;
    hhi: number;
  };
  fishing_method_distribution: Record<string, number>;
  boat_category_distribution: Record<string, number>;
  bias_alerts: string[];
  dataset_quality_status: string;
  operating_mode: OperatingMode;
  baseline_model_active: boolean;
}
