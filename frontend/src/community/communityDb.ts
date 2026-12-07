/**
 * MatsyaAI Maharashtra — IndexedDB Offline Store for Community Submissions.
 *
 * Guarantees locally saved trip drafts and queued submissions persist safely
 * across browser restarts / offline periods and are NEVER silently deleted before
 * confirmed server acknowledgement.
 */

import { openDB, type DBSchema, type IDBPDatabase } from 'idb';
import type { CommunityTrip, CommunityTripPayload, QueuedCommunitySubmission } from './types';

interface CommunityIDBSchema extends DBSchema {
  drafts: { key: string; value: Partial<CommunityTripPayload> & { updated_at: string } };
  outbox: {
    key: string;
    value: QueuedCommunitySubmission;
    indexes: { by_status: string };
  };
  cached_trips: { key: string; value: CommunityTrip };
}

const DB_NAME = 'matsya-community';
const DB_VERSION = 1;

let dbPromise: Promise<IDBPDatabase<CommunityIDBSchema>> | null = null;

function getCommunityDB(): Promise<IDBPDatabase<CommunityIDBSchema>> {
  if (!dbPromise) {
    dbPromise = openDB<CommunityIDBSchema>(DB_NAME, DB_VERSION, {
      upgrade(db) {
        if (!db.objectStoreNames.contains('drafts')) {
          db.createObjectStore('drafts');
        }
        if (!db.objectStoreNames.contains('outbox')) {
          const out = db.createObjectStore('outbox', { keyPath: 'client_submission_id' });
          out.createIndex('by_status', 'status');
        }
        if (!db.objectStoreNames.contains('cached_trips')) {
          db.createObjectStore('cached_trips', { keyPath: 'id' });
        }
      },
    });
  }
  return dbPromise;
}

export function newSubmissionId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID();
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  });
}

function draftKey(scope = 'anon'): string {
  return `active_trip_draft_${scope}`;
}

export async function saveTripDraft(draft: Partial<CommunityTripPayload>, scope = 'anon'): Promise<void> {
  const db = await getCommunityDB();
  await db.put('drafts', { ...draft, updated_at: new Date().toISOString() }, draftKey(scope));
}

export async function loadTripDraft(scope = 'anon'): Promise<(Partial<CommunityTripPayload> & { updated_at: string }) | null> {
  const db = await getCommunityDB();
  return (await db.get('drafts', draftKey(scope))) ?? null;
}

export async function clearTripDraft(scope = 'anon'): Promise<void> {
  const db = await getCommunityDB();
  await db.delete('drafts', draftKey(scope));
}

export async function clearAllCachedTripsAndDrafts(): Promise<void> {
  const db = await getCommunityDB();
  const tx = db.transaction(['drafts', 'cached_trips'], 'readwrite');
  await tx.objectStore('drafts').clear();
  await tx.objectStore('cached_trips').clear();
  await tx.done;
}

export async function queueTripOffline(item: QueuedCommunitySubmission): Promise<void> {
  const db = await getCommunityDB();
  await db.put('outbox', item);
}

export async function listOutboxSubmissions(): Promise<QueuedCommunitySubmission[]> {
  const db = await getCommunityDB();
  const all = await db.getAll('outbox');
  return all.sort((a, b) => b.created_at.localeCompare(a.created_at));
}

export async function updateOutboxItem(item: QueuedCommunitySubmission): Promise<void> {
  const db = await getCommunityDB();
  await db.put('outbox', item);
}

export async function cacheTripsOffline(trips: CommunityTrip[]): Promise<void> {
  const db = await getCommunityDB();
  const tx = db.transaction('cached_trips', 'readwrite');
  await tx.store.clear();
  for (const t of trips) {
    await tx.store.put(t);
  }
  await tx.done;
}

export async function loadCachedTripsOffline(): Promise<CommunityTrip[]> {
  const db = await getCommunityDB();
  const all = await db.getAll('cached_trips');
  return all.sort((a, b) => b.created_at.localeCompare(a.created_at));
}
