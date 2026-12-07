/**
 * MatsyaAI Maharashtra — Community Offline Outbox Sync & Photo Compression.
 */

import { ApiRequestError, getAuthToken, setAuthToken, submitCommunityTrip, uploadCommunityTripMedia } from './communityApi';
import { listOutboxSubmissions, updateOutboxItem } from './communityDb';
import type { QueuedCommunitySubmission } from './types';

export interface CommunitySyncSummary {
  attempted: number;
  synced: number;
  failed: number;
  remaining: number;
  authRequired: boolean;
  lastError: string | null;
}

let syncingPromise: Promise<CommunitySyncSummary> | null = null;

/**
 * Synchronize all queued or previously failed community trips idempotently using
 * `client_submission_id`. Queued records are NEVER silently discarded on failure,
 * already-uploaded photos are skipped on retry, and HTTP 401 pauses cleanly for re-auth.
 */
export async function syncCommunityOutbox(): Promise<CommunitySyncSummary> {
  if (syncingPromise) return syncingPromise;

  syncingPromise = (async () => {
    const items = await listOutboxSubmissions();
    const pending = items.filter((i) => i.status === 'queued' || i.status === 'failed');
    if (pending.length === 0) {
      return { attempted: 0, synced: 0, failed: 0, remaining: 0, authRequired: false, lastError: null };
    }
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      return { attempted: 0, synced: 0, failed: 0, remaining: pending.length, authRequired: false, lastError: 'Offline' };
    }
    if (!getAuthToken()) {
      return { attempted: 0, synced: 0, failed: 0, remaining: pending.length, authRequired: true, lastError: 'Sign in required' };
    }

    let synced = 0;
    let failed = 0;
    let authRequired = false;
    let lastError: string | null = null;

    for (const item of pending) {
      const syncingItem: QueuedCommunitySubmission = { ...item, status: 'syncing' };
      await updateOutboxItem(syncingItem);

      const photosCopy = (item.photos || []).map((p) => ({ ...p }));
      try {
        const res = await submitCommunityTrip(item.payload);
        for (let idx = 0; idx < photosCopy.length; idx++) {
          if (photosCopy[idx].uploaded) continue;
          await uploadCommunityTripMedia(res.trip.id, photosCopy[idx].blob, photosCopy[idx].name);
          photosCopy[idx].uploaded = true;
          await updateOutboxItem({ ...item, status: 'syncing', photos: photosCopy });
        }
        await updateOutboxItem({
          ...item,
          photos: photosCopy,
          status: 'synced',
          last_error: null,
        });
        synced += 1;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Sync failed';
        lastError = msg;
        const isAuth =
          (err instanceof ApiRequestError && err.status === 401)
          || /\b401\b|expired|revoked|authentication required/i.test(msg);
        if (isAuth) {
          authRequired = true;
          setAuthToken(null);
          await updateOutboxItem({
            ...item,
            photos: photosCopy,
            status: 'queued',
            last_error: 'Session expired — sign in to resume sync',
          });
          break;
        }
        failed += 1;
        await updateOutboxItem({
          ...item,
          photos: photosCopy,
          status: 'failed',
          retry_count: item.retry_count + 1,
          last_error: msg,
        });
      }
    }

    const after = await listOutboxSubmissions();
    const remaining = after.filter((i) => i.status === 'queued' || i.status === 'failed').length;
    return {
      attempted: pending.length,
      synced,
      failed,
      remaining,
      authRequired,
      lastError,
    };
  })().finally(() => {
    syncingPromise = null;
  });

  return syncingPromise;
}

/** Downscale photos on low-end mobile devices before offline storage or upload. */
export async function compressImageForUpload(file: File, maxDim = 1280, quality = 0.78): Promise<Blob> {
  if (!file.type.startsWith('image/') || typeof document === 'undefined') {
    return file;
  }
  try {
    const imgUrl = URL.createObjectURL(file);
    try {
      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = reject;
        el.src = imgUrl;
      });
      const scale = Math.min(1, maxDim / Math.max(img.width || 1, img.height || 1));
      const w = Math.max(1, Math.round(img.width * scale));
      const h = Math.max(1, Math.round(img.height * scale));
      const canvas = document.createElement('canvas');
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext('2d');
      if (!ctx) return file;
      ctx.drawImage(img, 0, 0, w, h);
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality));
      return blob || file;
    } finally {
      URL.revokeObjectURL(imgUrl);
    }
  } catch {
    return file;
  }
}
