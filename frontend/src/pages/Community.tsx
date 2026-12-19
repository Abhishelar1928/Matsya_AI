/**
 * MatsyaAI Community Intelligence Network — Mobile-First Contributor & Verification Workspace.
 */

import { useCallback, useEffect, useState } from 'react';
import {
  Award, CheckCircle2, Clock, Edit2, LogOut, PlusCircle, RefreshCw, ShieldCheck, Trash2, Users, WifiOff,
} from 'lucide-react';
import { Badge, Button, Card, Metric, PageHeader, Segmented } from '../components/ui';
import { useOnline } from '../expedition/components/ExpeditionMode';
import { useLang } from '../lib/lang';
import type { Location } from '../lib/router';
import { AdminVerificationPanel } from '../community/AdminVerificationPanel';
import { CommunityAuth } from '../community/CommunityAuth';
import {
  deleteCommunityAccount,
  fetchCommunityProfile,
  fetchMyContributions,
  fetchMyTrips,
  getAuthToken,
  logoutContributor,
  updateConsentPreferences,
} from '../community/communityApi';
import { cacheTripsOffline, clearAllCachedTripsAndDrafts, listOutboxSubmissions, loadCachedTripsOffline } from '../community/communityDb';
import { syncCommunityOutbox } from '../community/communitySync';
import { TripSubmissionWizard } from '../community/TripSubmissionWizard';
import type {
  CommunityProfileResponse,
  CommunityTrip,
  CommunityUser,
  ContributionHistoryItem,
  QueuedCommunitySubmission,
} from '../community/types';

export function Community({ loc: _loc }: { loc: Location }) {
  const { tr } = useLang();
  const online = useOnline();

  const [hasToken, setHasToken] = useState<boolean>(() => Boolean(getAuthToken()));
  const [profile, setProfile] = useState<CommunityProfileResponse | null>(null);
  const [trips, setTrips] = useState<CommunityTrip[]>([]);
  const [contributions, setContributions] = useState<ContributionHistoryItem[]>([]);
  const [outbox, setOutbox] = useState<QueuedCommunitySubmission[]>([]);
  const [view, setView] = useState<'dashboard' | 'submit' | 'profile' | 'admin'>('dashboard');
  const [editingTrip, setEditingTrip] = useState<CommunityTrip | null>(null);
  const [syncNotice, setSyncNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadOfflineOutbox = useCallback(async () => {
    try {
      const items = await listOutboxSubmissions();
      setOutbox(items);
    } catch {
      /* indexedDB unavailable in restricted environments */
    }
  }, []);

  const loadAll = useCallback(async () => {
    await loadOfflineOutbox();
    if (!getAuthToken()) {
      setHasToken(false);
      return;
    }
    setLoading(true);
    try {
      const [prof, myTrips, myContrib] = await Promise.all([
        fetchCommunityProfile(),
        fetchMyTrips(),
        fetchMyContributions(),
      ]);
      setProfile(prof);
      setTrips(myTrips.trips);
      setContributions(myContrib.history);
      await cacheTripsOffline(myTrips.trips).catch(() => {});
    } catch {
      const cached = await loadCachedTripsOffline().catch(() => []);
      if (cached.length > 0) setTrips(cached);
    } finally {
      setLoading(false);
    }
  }, [loadOfflineOutbox]);

  useEffect(() => {
    void loadAll();
  }, [loadAll, hasToken]);

  const handleSyncNow = useCallback(async () => {
    const res = await syncCommunityOutbox();
    await loadOfflineOutbox();
    if (res.authRequired) {
      setHasToken(false);
      setSyncNotice(tr(
        'Your session expired. Sign in again to sync your locally queued trips.',
        'सत्र कालबाह्य झाले आहे. जतन केलेल्या सफरी सिंक करण्यासाठी पुन्हा प्रवेश करा.',
      ));
      return;
    }
    if (res.synced > 0) {
      setSyncNotice(tr(
        `Synced ${res.synced} offline trip(s). Initial status: pending verification.`,
        `${res.synced} ऑफलाइन सफरी सिंक झाल्या. स्थिती: पडताळणीसाठी प्रलंबित.`,
      ));
      await loadAll();
    } else if (res.failed > 0 && res.lastError) {
      setSyncNotice(tr(`Sync paused: ${res.lastError}`, `सिंक थांबले: ${res.lastError}`));
    }
  }, [loadAll, loadOfflineOutbox, tr]);

  useEffect(() => {
    if (online && hasToken) {
      void handleSyncNow();
    }
  }, [online, hasToken]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAuthenticated = (_user: CommunityUser) => {
    setHasToken(true);
    setView('dashboard');
  };

  const handleLogout = () => {
    logoutContributor();
    void clearAllCachedTripsAndDrafts().catch(() => {});
    setHasToken(false);
    setProfile(null);
    setTrips([]);
    setView('dashboard');
  };

  const handleToggleConsent = async (field: 'consent_data_collection' | 'consent_ml_training', val: boolean) => {
    const res = await updateConsentPreferences({ [field]: val });
    setProfile((prev) => (prev ? { ...prev, user: res.user } : prev));
  };

  const handleDeleteAccount = async () => {
    await deleteCommunityAccount();
    handleLogout();
  };

  if (!hasToken) {
    return (
      <div className="stack">
        <PageHeader
          title={tr('Community Intelligence Network', 'मत्स्यAI समुदाय नेटवर्क')}
          description={tr(
            'Contribute real-world fishing and zero-catch observations along Maharashtra to improve marine forecasts safely.',
            'महाराष्ट्र किनाऱ्यावरील वास्तविक मासेमारी व शून्य-पकड निरीक्षणे नोंदवून अचूक अंदाज तयार करण्यात मदत करा.',
          )}
        />
        <CommunityAuth onAuthenticated={handleAuthenticated} />
      </div>
    );
  }

  const pendingQueueCount = outbox.filter((o) => o.status === 'queued' || o.status === 'failed').length;
  const isAdmin = profile?.user.role === 'admin';

  if (view === 'submit') {
    return (
      <TripSubmissionWizard
        editingTrip={editingTrip}
        draftScope={profile?.user.id || 'anon'}
        onCancel={() => { setEditingTrip(null); setView('dashboard'); }}
        onSubmitted={(mode) => {
          setEditingTrip(null);
          setView('dashboard');
          setSyncNotice(
            mode === 'offline'
              ? tr(
                  'Saved safely on your device (IndexedDB). It will sync automatically when connectivity returns.',
                  'माहिती फोनवर सुरक्षित जतन झाली आहे. इंटरनेट सुरू होताच आपोआप सिंक होईल.',
                )
              : tr(
                  'Trip submitted for review! Status: pending verification.',
                  'सफर पडताळणीसाठी पाठवली आहे! स्थिती: प्रलंबित.',
                ),
          );
          void loadAll();
        }}
      />
    );
  }

  return (
    <div className="stack">
      <PageHeader
        title={tr('Community Intelligence', 'समुदाय माहिती नेटवर्क')}
        description={
          profile
            ? tr(
                `Welcome, ${profile.user.display_name} (${profile.user.home_district || 'Maharashtra'})`,
                `स्वागत आहे, ${profile.user.display_name}`,
              )
            : tr('Maharashtra Fisherman Contribution & Verification Network', 'महाराष्ट्र मच्छीमार योगदान नेटवर्क')
        }
        actions={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <Segmented<'dashboard' | 'profile' | 'admin'>
              label={tr('Community view', 'दृश्य')}
              value={view === 'admin' || view === 'profile' ? view : 'dashboard'}
              onChange={(v) => setView(v)}
              options={[
                { value: 'dashboard', label: tr('Dashboard', 'डॅशबोर्ड') },
                { value: 'profile', label: tr('Profile & Privacy', 'प्रोफाइल व गोपनीयता') },
                ...(isAdmin ? [{ value: 'admin' as const, label: tr('Admin Verify', 'प्रशासक तपासणी') }] : []),
              ]}
            />
            <Button
              variant="primary"
              size="sm"
              icon={PlusCircle}
              onClick={() => { setEditingTrip(null); setView('submit'); }}
            >
              {tr('Submit Fishing Trip', 'सफर नोंदवा')}
            </Button>
            <Button variant="ghost" size="sm" icon={LogOut} onClick={handleLogout} aria-label={tr('Sign out', 'बाहेर पडा')} />
          </div>
        }
      />

      {syncNotice && (
        <div role="status" style={{ padding: '10px 14px', borderRadius: 8, background: 'var(--primary-subtle)', border: '1px solid var(--primary-border)', fontSize: 13 }}>
          {syncNotice}
        </div>
      )}

      {view === 'admin' && isAdmin ? (
        <AdminVerificationPanel />
      ) : view === 'profile' && profile ? (
        <div className="grid-2">
          <Card title={tr('Contributor Profile & Reliability', 'योगदानकर्ता प्रोफाइल')}>
            <dl className="kv">
              <dt>{tr('Display Name', 'नाव')}</dt>
              <dd>{profile.user.display_name}</dd>
              <dt>{tr('District', 'जिल्हा')}</dt>
              <dd>{profile.user.home_district || '—'}</dd>
              <dt>{tr('Contribution Points', 'योगदान गुण')}</dt>
              <dd className="fw-600">{profile.stats.contribution_points}</dd>
              <dt>{tr('Verified / Total Trips', 'पडताळलेल्या / एकूण सफरी')}</dt>
              <dd>{profile.stats.verified_trips} / {profile.stats.total_submissions}</dd>
              <dt>{tr('Reliability Score (internal audit)', 'विश्वासार्हता गुण')}</dt>
              <dd>{(profile.user.reliability_score * 100).toFixed(0)}%</dd>
            </dl>
            <div style={{ marginTop: 12 }}>
              <div className="text-xs fw-600 text-muted" style={{ marginBottom: 6 }}>
                {tr('Recent Contribution Point Awards', 'अलीकडील गुण नोंदी')}
              </div>
              {contributions.length === 0 ? (
                <div className="text-xs text-muted">{tr('Points are awarded after an administrator verifies your trip.', 'तुमच्या सफरीची पडताळणी झाल्यावर गुण दिले जातात.')}</div>
              ) : (
                <div style={{ display: 'grid', gap: 4 }}>
                  {contributions.slice(0, 8).map((c) => (
                    <div key={c.id} className="text-xs" style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span>{c.reason}</span>
                      <span className="fw-600">+{c.points_awarded}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>

          <Card title={tr('Privacy, Consent & Account Retention', 'गोपनीयता आणि संमती')}>
            <div style={{ display: 'grid', gap: 12, fontSize: 13 }}>
              <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                <input
                  type="checkbox"
                  checked={profile.user.consent_data_collection}
                  onChange={(e) => void handleToggleConsent('consent_data_collection', e.target.checked)}
                />
                <span>{tr('Allow MatsyaAI to store my submitted trips privately.', 'माझ्या सफरी खाजगीरीत्या जतन करण्यास संमती आहे.')}</span>
              </label>
              <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                <input
                  type="checkbox"
                  checked={profile.user.consent_ml_training}
                  disabled={!profile.user.consent_data_collection}
                  onChange={(e) => void handleToggleConsent('consent_ml_training', e.target.checked)}
                />
                <span>{tr('Allow verified, anonymized observations in experimental ML training.', 'पडताळलेली माहिती संशोधन मॉडेल सुधारण्यासाठी वापरण्यास संमती आहे.')}</span>
              </label>
              <div className="text-xs text-muted">
                {tr(
                  'Individual fishing spots are never displayed on public maps. Public maps only show aggregated 0.25° grid statistics with >=3 verified reports from >=2 contributors.',
                  'वैयक्तिक मासेमारी ठिकाणे कधीही सार्वजनिक नकाशावर दाखवली जात नाहीत. फक्त एकत्रित सांख्यिकी दर्शवली जाते.',
                )}
              </div>
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
                <Button type="button" variant="secondary" size="sm" icon={Trash2} onClick={() => void handleDeleteAccount()}>
                  {tr('Delete My Account & Exclude My Trips', 'माझे खाते आणि सफरी हटवा')}
                </Button>
              </div>
            </div>
          </Card>
        </div>
      ) : (
        <>
          <div className="grid-kpi">
            <Metric label={tr('Total Trips', 'एकूण सफरी')} icon={Users} value={profile?.stats.total_submissions ?? trips.length} sub={tr('All submitted trips', 'सर्व नोंदवलेल्या सफरी')} />
            <Metric label={tr('Verified Trips', 'पडताळलेल्या सफरी')} icon={CheckCircle2} value={profile?.stats.verified_trips ?? 0} sub={tr('Eligible after consent & review', 'तपासणीनंतर पात्र')} />
            <Metric label={tr('Pending Review', 'प्रलंबित तपासणी')} icon={Clock} value={profile?.stats.pending_submissions ?? 0} sub={tr('Awaiting verification', 'पडताळणी बाकी')} />
            <Metric label={tr('Contribution Points', 'योगदान गुण')} icon={Award} value={profile?.stats.contribution_points ?? 0} sub={tr('Effort-based, never catch weight', 'नोंदणीवर आधारित (वजनावर नाही)')} />
          </div>

          {pendingQueueCount > 0 && (
            <Card
              title={tr(`Offline Queue (${pendingQueueCount} waiting to sync)`, `ऑफलाइन रांग (${pendingQueueCount} बाकी)`)}
              actions={
                <Button type="button" size="sm" variant="primary" icon={RefreshCw} disabled={!online} onClick={() => void handleSyncNow()}>
                  {online ? tr('Sync Now', 'आता सिंक करा') : tr('Waiting for Internet', 'इंटरनेटची प्रतीक्षा')}
                </Button>
              }
            >
              <div style={{ display: 'grid', gap: 6 }}>
                {outbox.filter((o) => o.status !== 'synced').map((o) => (
                  <div key={o.client_submission_id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13 }}>
                    <span>
                      {o.payload.trip_date} · {o.payload.departure_location} ({o.payload.is_zero_catch ? 'Zero catch' : `${o.payload.catches.length} species`})
                    </span>
                    <Badge tone={o.status === 'failed' ? 'warning' : 'neutral'} icon={WifiOff}>
                      {o.status} {o.retry_count > 0 ? `(retries: ${o.retry_count})` : ''}
                    </Badge>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <div className="grid-2">
            <Card
              title={tr('Recent Trip History', 'अलीकडील सफरींचा इतिहास')}
              actions={
                <Button type="button" size="sm" variant="ghost" icon={RefreshCw} disabled={loading} onClick={() => void loadAll()}>
                  {tr('Refresh', 'ताजे करा')}
                </Button>
              }
            >
              {trips.length === 0 ? (
                <div className="text-sm text-muted">
                  {tr(
                    'No trips logged yet. Tap "Submit Fishing Trip" above to log your first trip (works offline too!).',
                    'अद्याप कोणतीही सफर नोंदवलेली नाही. पहिली सफर नोंदवण्यासाठी वरील "सफर नोंदवा" बटण दाबा.',
                  )}
                </div>
              ) : (
                <div style={{ display: 'grid', gap: 8 }}>
                  {trips.slice(0, 10).map((t) => (
                    <div
                      key={t.id}
                      style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 8 }}
                    >
                      <div>
                        <div className="fw-600" style={{ fontSize: 13.5 }}>
                          {t.trip_date} · {t.departure_location}
                        </div>
                        <div className="text-xs text-muted">
                          {t.fishing_duration_hours} h · {t.is_zero_catch ? tr('Zero catch (0 kg)', 'शून्य पकड (0 kg)') : `${t.total_catch_kg} kg (${t.catches.length} sp.)`} · {t.grid_cell_id}
                        </div>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Badge tone={t.verification_status === 'verified' ? 'success' : t.verification_status === 'rejected' ? 'danger' : t.verification_status === 'flagged' ? 'warning' : 'info'}>
                          {t.verification_status}
                        </Badge>
                        {t.verification_status !== 'verified' && (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            icon={Edit2}
                            aria-label={tr('Edit trip', 'सफर बदला')}
                            onClick={() => { setEditingTrip(t); setView('submit'); }}
                          />
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card title={tr('How MatsyaAI Community Protects Fishermen', 'मत्स्यAI मच्छीमारांचे संरक्षण कसे करते')}>
              <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8, color: 'var(--text-secondary)', fontSize: 13 }}>
                <li style={{ display: 'flex', gap: 6 }}>
                  <ShieldCheck size={16} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden />
                  <span>{tr('Your exact GPS fishing spot stays strictly private. Public maps only show 0.25° summaries when >=3 verified trips from >=2 boats overlap.', 'तुमचे अचूक GPS ठिकाण खाजगी राहते; सार्वजनिक नकाशावर फक्त एकत्रित माहिती दिसते.')}</span>
                </li>
                <li>{tr('Zero-catch trips earn full catch-documentation points so honest reporting avoids biased predictions.', 'शून्य-पकड नोंदीसही पूर्ण गुण मिळतात, त्यामुळे अंदाज निष्पक्ष राहतात.')}</li>
                <li>{tr('Unverified submissions NEVER enter production ML models automatically. The baseline model remains active until community models pass scientific validation.', 'पडताळणीशिवाय कोणतीही माहिती मूळ मॉडेलमध्ये वापरली जात नाही.')}</li>
                <li>{tr('Works offline while at sea: trips queue safely in your browser IndexedDB and sync automatically once signal returns.', 'समुद्रात इंटरनेट नसतानाही माहिती जतन होते आणि रेंज मिळताच आपोआप सिंक होते.')}</li>
              </ul>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
