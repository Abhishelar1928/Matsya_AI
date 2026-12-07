/**
 * MatsyaAI Maharashtra — Community Intelligence Network API Client.
 */

import type {
  CommunityCoverageStats,
  CommunityProfileResponse,
  CommunityTrip,
  CommunityTripPayload,
  CommunityUser,
  ContributionHistoryItem,
  TripMediaItem,
  VerificationStatus,
} from './types';

const TOKEN_STORAGE_KEY = 'matsya_community_token';
const API_BASE = '/api/v1';

export class ApiRequestError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiRequestError';
    this.status = status;
  }
}

export function getAuthToken(): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(TOKEN_STORAGE_KEY) : null;
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (typeof localStorage === 'undefined') return;
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    /* ignore storage restrictions */
  }
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(init.headers || {});
  if (!headers.has('Content-Type') && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const errJson = await resp.json();
      if (typeof errJson?.detail === 'string') msg = errJson.detail;
      else if (Array.isArray(errJson?.detail?.errors)) msg = errJson.detail.errors.join(' ');
    } catch {
      /* keep status message */
    }
    throw new ApiRequestError(msg, resp.status);
  }
  return resp.json() as Promise<T>;
}

export async function registerContributor(payload: {
  username: string;
  password: string;
  display_name: string;
  home_district?: string;
  preferred_language: 'en' | 'mr';
  consent_data_collection: boolean;
  consent_ml_training: boolean;
  admin_bootstrap_key?: string;
}): Promise<{ access_token: string; user: CommunityUser }> {
  const res = await requestJson<{ access_token: string; user: CommunityUser }>('/community/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  setAuthToken(res.access_token);
  return res;
}

export async function loginContributor(username: string, password: string): Promise<{ access_token: string; user: CommunityUser }> {
  const res = await requestJson<{ access_token: string; user: CommunityUser }>('/community/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
  setAuthToken(res.access_token);
  return res;
}

export function logoutContributor(): void {
  const token = getAuthToken();
  if (token && typeof fetch !== 'undefined') {
    void fetch(`${API_BASE}/community/auth/logout`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {});
  }
  setAuthToken(null);
}

export async function fetchCommunityProfile(): Promise<CommunityProfileResponse> {
  return requestJson<CommunityProfileResponse>('/community/profile');
}

export async function updateConsentPreferences(payload: {
  preferred_language?: 'en' | 'mr';
  home_district?: string | null;
  consent_data_collection?: boolean;
  consent_ml_training?: boolean;
}): Promise<{ user: CommunityUser }> {
  return requestJson<{ user: CommunityUser }>('/community/profile/consent', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteCommunityAccount(): Promise<{ status: string }> {
  const res = await requestJson<{ status: string }>('/community/account', { method: 'DELETE' });
  setAuthToken(null);
  return res;
}

export async function submitCommunityTrip(payload: CommunityTripPayload): Promise<{ trip: CommunityTrip; deduplicated: boolean }> {
  return requestJson<{ trip: CommunityTrip; deduplicated: boolean }>('/community/trips', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateCommunityTrip(tripId: string, payload: CommunityTripPayload): Promise<{ trip: CommunityTrip }> {
  return requestJson<{ trip: CommunityTrip }>(`/community/trips/${encodeURIComponent(tripId)}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export async function uploadCommunityTripMedia(tripId: string, file: Blob, filename = 'catch.jpg'): Promise<{ media: TripMediaItem }> {
  const fd = new FormData();
  fd.append('file', file, filename);
  return requestJson<{ media: TripMediaItem }>(`/community/trips/${encodeURIComponent(tripId)}/media`, {
    method: 'POST',
    body: fd,
  });
}

export async function fetchAuthenticatedMediaUrl(mediaPath: string): Promise<string> {
  const token = getAuthToken();
  const url = mediaPath.startsWith('/api/') ? mediaPath : `${API_BASE}${mediaPath}`;
  const resp = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) throw new Error('Unable to load private photograph');
  const blob = await resp.blob();
  return URL.createObjectURL(blob);
}

export async function fetchMyTrips(): Promise<{ trips: CommunityTrip[] }> {
  return requestJson<{ trips: CommunityTrip[] }>('/community/trips/me');
}

export async function fetchMyContributions(): Promise<{ total_points: number; history: ContributionHistoryItem[] }> {
  return requestJson<{ total_points: number; history: ContributionHistoryItem[] }>('/community/contributions');
}

// --- Admin RBAC Endpoints ---
export async function fetchAdminPendingTrips(statusFilter?: VerificationStatus): Promise<{ count: number; trips: CommunityTrip[] }> {
  const q = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
  return requestJson<{ count: number; trips: CommunityTrip[] }>(`/admin/community/pending${q}`);
}

export async function fetchAdminTripDetail(tripId: string): Promise<{ trip: CommunityTrip }> {
  return requestJson<{ trip: CommunityTrip }>(`/admin/community/trips/${encodeURIComponent(tripId)}`);
}

export async function verifyAdminTrip(
  tripId: string,
  newStatus: VerificationStatus,
  verificationNotes?: string,
): Promise<{ trip: CommunityTrip; points_awarded: number }> {
  return requestJson<{ trip: CommunityTrip; points_awarded: number }>(`/admin/community/trips/${encodeURIComponent(tripId)}/verify`, {
    method: 'PATCH',
    body: JSON.stringify({ new_status: newStatus, verification_notes: verificationNotes || null }),
  });
}

export async function fetchAdminDatasetStats(): Promise<CommunityCoverageStats> {
  return requestJson<CommunityCoverageStats>('/admin/community/dataset/stats');
}

export async function exportAdminDataset(): Promise<{
  export_version: string;
  verified_ml_consented_count: number;
  dataset_summary: CommunityCoverageStats;
  records: CommunityTrip[];
}> {
  return requestJson('/admin/community/dataset/export', { method: 'POST' });
}
