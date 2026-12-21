/**
 * MatsyaAI Community — Administrator Verification Queue & Bias/Coverage Dashboard.
 */

import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Download, Flag, ShieldAlert, XCircle } from 'lucide-react';
import { Badge, Button, Card, Metric } from '../components/ui';
import { useLang } from '../lib/lang';
import {
  exportAdminDataset,
  fetchAdminDatasetStats,
  fetchAdminPendingTrips,
  fetchAdminTripDetail,
  fetchAuthenticatedMediaUrl,
  verifyAdminTrip,
} from './communityApi';
import { LocationPickerMap } from './LocationPickerMap';
import type { CommunityCoverageStats, CommunityTrip, VerificationStatus } from './types';

function modeTone(mode: CommunityCoverageStats['operating_mode']): 'neutral' | 'warning' | 'success' {
  if (mode === 'COMMUNITY_ENHANCED_MODE') return 'success';
  if (mode === 'EXPERIMENTAL_MODE') return 'warning';
  return 'neutral';
}

export function AdminVerificationPanel() {
  const { tr } = useLang();
  const [subTab, setSubTab] = useState<'queue' | 'coverage'>('queue');
  const [statusFilter, setStatusFilter] = useState<VerificationStatus | 'all_queue'>('all_queue');
  const [queue, setQueue] = useState<CommunityTrip[]>([]);
  const [selected, setSelected] = useState<CommunityTrip | null>(null);
  const [notes, setNotes] = useState('');
  const [stats, setStats] = useState<CommunityCoverageStats | null>(null);
  const [photoUrls, setPhotoUrls] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const loadQueue = async () => {
    setBusy(true);
    try {
      const res = await fetchAdminPendingTrips(statusFilter === 'all_queue' ? undefined : statusFilter);
      setQueue(res.trips);
      if (selected) {
        const ref = await fetchAdminTripDetail(selected.id);
        setSelected(ref.trip);
      }
    } finally {
      setBusy(false);
    }
  };

  const loadStats = async () => {
    const s = await fetchAdminDatasetStats();
    setStats(s);
  };

  useEffect(() => {
    void loadQueue();
    void loadStats();
  }, [statusFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let active = true;
    const urls: string[] = [];
    setPhotoUrls({});
    if (selected?.media?.length) {
      Promise.all(
        selected.media.map(async (m) => {
          const url = await fetchAuthenticatedMediaUrl(m.url);
          urls.push(url);
          return [m.id, url] as const;
        }),
      )
        .then((pairs) => {
          if (active) setPhotoUrls(Object.fromEntries(pairs));
        })
        .catch(() => { /* ignore */ });
    }
    return () => {
      active = false;
      urls.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [selected?.id]);

  const handleSelectTrip = async (trip: CommunityTrip) => {
    const res = await fetchAdminTripDetail(trip.id);
    setSelected(res.trip);
    setNotes('');
    setMsg(null);
  };

  const handleVerifyAction = async (newStatus: VerificationStatus) => {
    if (!selected) return;
    setBusy(true);
    setMsg(null);
    try {
      const res = await verifyAdminTrip(selected.id, newStatus, notes);
      setMsg(tr(
        `Status updated to ${newStatus}. Contribution points awarded: ${res.points_awarded}.`,
        `स्थिती ${newStatus} केली. दिलेले गुण: ${res.points_awarded}.`,
      ));
      await loadQueue();
      await loadStats();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setBusy(false);
    }
  };

  const handleExportDataset = async () => {
    const exp = await exportAdminDataset();
    const blob = new Blob([JSON.stringify(exp, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${exp.export_version}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="stack">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button type="button" size="sm" variant={subTab === 'queue' ? 'primary' : 'secondary'} onClick={() => setSubTab('queue')}>
            {tr(`Verification Queue (${queue.length})`, `पडताळणी रांग (${queue.length})`)}
          </Button>
          <Button type="button" size="sm" variant={subTab === 'coverage' ? 'primary' : 'secondary'} onClick={() => setSubTab('coverage')}>
            {tr('Coverage & Bias Dashboard', 'डेटा व्याप्ती व पक्षपात डॅशबोर्ड')}
          </Button>
        </div>
        {stats && (
          <Badge tone={modeTone(stats.operating_mode)}>
            {stats.operating_mode.replace(/_/g, ' ')}
          </Badge>
        )}
      </div>

      {subTab === 'queue' && (
        <div className="grid-2">
          <Card
            title={tr('Submitted Trips', 'नोंदवलेल्या सफरी')}
            actions={
              <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value as VerificationStatus | 'all_queue')}>
                <option value="all_queue">{tr('Pending & Flagged', 'प्रलंबित आणि संशयित')}</option>
                <option value="pending">{tr('Pending only', 'फक्त प्रलंबित')}</option>
                <option value="flagged">{tr('Flagged only', 'फक्त संशयित')}</option>
                <option value="verified">{tr('Verified', 'पडताळलेले')}</option>
                <option value="rejected">{tr('Rejected', 'नाकारलेले')}</option>
              </select>
            }
          >
            <div style={{ display: 'grid', gap: 8 }}>
              {queue.length === 0 && (
                <div className="text-sm text-muted">{tr('No submissions in this queue.', 'या यादीत नोंदी नाहीत.')}</div>
              )}
              {queue.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => void handleSelectTrip(t)}
                  style={{
                    textAlign: 'left',
                    padding: 10,
                    borderRadius: 8,
                    border: selected?.id === t.id ? '2px solid var(--primary)' : '1px solid var(--border)',
                    background: 'var(--surface)',
                    color: 'var(--text)',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="fw-600">{t.trip_date} · {t.departure_location}</span>
                    <Badge tone={t.verification_status === 'verified' ? 'success' : t.verification_status === 'rejected' ? 'danger' : t.verification_status === 'flagged' ? 'warning' : 'info'}>
                      {t.verification_status}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted" style={{ marginTop: 4 }}>
                    {t.contributor?.display_name || 'Contributor'} · {t.is_zero_catch ? 'Zero catch' : `${t.total_catch_kg} kg`} · Quality score {((t.quality_score ?? 0) * 100).toFixed(0)}%
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <Card title={tr('Inspector Detail & Audit', 'तपशीलवार पडताळणी')}>
            {!selected ? (
              <div className="text-sm text-muted">{tr('Select a submission from the queue to inspect GPS location, catches, photos, and validation checks.', 'तपासण्यासाठी रांगेतील एक नोंद निवडा.')}</div>
            ) : (
              <div style={{ display: 'grid', gap: 12 }}>
                <LocationPickerMap latitude={selected.fishing_latitude} longitude={selected.fishing_longitude} onSelect={() => {}} readOnly height={210} />
                <dl className="kv">
                  <dt>{tr('Contributor', 'योगदानकर्ता')}</dt>
                  <dd>{selected.contributor?.display_name} (Reliability: {((selected.contributor?.reliability_score ?? 0.5) * 100).toFixed(0)}%)</dd>
                  <dt>{tr('Exact GPS (Admin Only)', 'अचूक GPS (केवळ प्रशासक)')}</dt>
                  <dd className="kbd-coord">{selected.fishing_latitude.toFixed(4)}° N, {selected.fishing_longitude.toFixed(4)}° E · {selected.grid_cell_id}</dd>
                  <dt>{tr('Duration & Gear', 'कालावधी आणि पद्धत')}</dt>
                  <dd>{selected.fishing_duration_hours} h · {selected.fishing_method} · {selected.boat_category}</dd>
                  <dt>{tr('Catch & CPUE', 'पकड आणि CPUE')}</dt>
                  <dd>{selected.is_zero_catch ? 'Zero catch (0 kg)' : `${selected.total_catch_kg} kg (${selected.cpue_kg_per_hour} kg/h)`}</dd>
                  <dt>{tr('Quality Index (not fishing prob)', 'गुणवत्ता गुण (संभाव्यता नाही)')}</dt>
                  <dd>{((selected.quality_score ?? 0) * 100).toFixed(0)}%</dd>
                  <dt>{tr('Cross-validation', 'इतर स्रोतांशी तुलना')}</dt>
                  <dd className="text-xs">{selected.cross_validation?.ais_note || selected.cross_validation?.corroboration_status}</dd>
                </dl>

                {selected.quality_flags && selected.quality_flags.length > 0 && (
                  <div style={{ padding: 8, background: 'var(--warning-bg)', borderRadius: 6, border: '1px solid var(--warning-border)', fontSize: 12.5 }}>
                    <strong>{tr('Auto-validation flags:', 'स्वयंचलित सूचना:')}</strong> {selected.quality_flags.join(', ')}
                  </div>
                )}

                {selected.media && selected.media.length > 0 && (
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    {selected.media.map((m) => (
                      photoUrls[m.id] ? (
                        <img key={m.id} src={photoUrls[m.id]} alt="Submitted catch evidence" style={{ width: 120, height: 90, objectFit: 'cover', borderRadius: 6, border: '1px solid var(--border)' }} />
                      ) : (
                        <div key={m.id} className="text-xs text-muted">Loading photo…</div>
                      )
                    ))}
                  </div>
                )}

                <label className="field">
                  <span className="field-label">{tr('Verification Notes', 'पडताळणी टिपण')}</span>
                  <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={tr('Audit reason or field cross-check note…', 'तपासणी कारण…')} />
                </label>

                {msg && <div className="text-xs" style={{ color: 'var(--accent-text)', fontWeight: 600 }}>{msg}</div>}

                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <Button type="button" size="sm" variant="primary" icon={CheckCircle2} disabled={busy} onClick={() => void handleVerifyAction('verified')}>
                    {tr('Approve (Verify)', 'मंजूर करा')}
                  </Button>
                  <Button type="button" size="sm" variant="secondary" icon={Flag} disabled={busy} onClick={() => void handleVerifyAction('flagged')}>
                    {tr('Flag', 'संशयित चिन्हांकित करा')}
                  </Button>
                  <Button type="button" size="sm" variant="secondary" icon={XCircle} disabled={busy} onClick={() => void handleVerifyAction('rejected')}>
                    {tr('Reject', 'नाकारा')}
                  </Button>
                </div>

                {selected.verification_logs && selected.verification_logs.length > 0 && (
                  <div style={{ borderTop: '1px solid var(--border)', paddingTop: 8 }}>
                    <div className="text-xs fw-600 text-muted" style={{ marginBottom: 4 }}>{tr('Verification Audit Trail', 'पडताळणी इतिहास')}</div>
                    {selected.verification_logs.map((l) => (
                      <div key={l.id} className="text-xs text-muted">
                        {l.created_at.slice(0, 16)} · {l.previous_status} → <strong>{l.new_status}</strong> {l.verification_notes ? `· ${l.verification_notes}` : ''}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      )}

      {subTab === 'coverage' && stats && (
        <div className="stack">
          <div className="grid-kpi">
            <Metric label={tr('Total Submitted', 'एकूण नोंदी')} value={stats.total_submitted} sub={`${stats.total_pending} pending · ${stats.total_flagged} flagged`} />
            <Metric label={tr('Verified Observations', 'पडताळलेल्या नोंदी')} value={stats.total_verified} sub={`${stats.unique_contributors_verified} unique verified contributors`} />
            <Metric label={tr('Spatial Coverage', 'क्षेत्रीय व्याप्ती')} value={`${stats.spatial_coverage_pct}%`} sub={`${stats.spatial_coverage_cells} / 97 cells (${stats.insufficient_observation_cells} insufficient)`} />
            <Metric label={tr('Zero-Catch Ratio', 'शून्य-पकड प्रमाण')} value={`${(stats.zero_catch_ratio * 100).toFixed(1)}%`} sub={`Top contributor share: ${(stats.contributor_concentration.top1_share * 100).toFixed(0)}%`} />
          </div>

          <div className="grid-2">
            <Card title={tr('Safe Operating Mode & Bias Monitor', 'सुरक्षित कार्यप्रणाली आणि पक्षपात तपासणी')}>
              <div style={{ display: 'grid', gap: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="fw-600">{tr('Active ML Operating Mode', 'सक्रिय मॉडेल स्थिती')}</span>
                  <Badge tone={modeTone(stats.operating_mode)}>{stats.operating_mode}</Badge>
                </div>
                <div className="text-xs text-muted">
                  {stats.baseline_model_active
                    ? tr(
                        'Original frozen Phase 4 model remains active as production baseline. Verified community data is isolated until validation criteria are passed.',
                        'मूळ प्रमाणित फेज ४ मॉडेल उत्पादन प्रणालीवर सक्रिय आहे. समुदाय डेटा वेगळ्या चाचणी पाइपलाइनमध्ये ठेवला आहे.',
                      )
                    : tr('Community-enhanced model validated and active with automatic baseline fallback.', 'समुदाय-सुधारित मॉडेल सक्रिय.')}
                </div>
                {stats.bias_alerts.length > 0 && (
                  <div style={{ padding: 10, borderRadius: 8, background: 'var(--warning-bg)', border: '1px solid var(--warning-border)', fontSize: 12.5 }}>
                    <div className="fw-600" style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                      <AlertTriangle size={14} aria-hidden />
                      {tr('Dataset Reliability & Bias Alerts', 'डेटा विश्वासार्हता सूचना')}
                    </div>
                    <ul style={{ margin: 0, paddingLeft: 18 }}>
                      {stats.bias_alerts.map((a) => <li key={a}>{a.replace(/_/g, ' ')}</li>)}
                    </ul>
                  </div>
                )}
                <Button type="button" variant="secondary" size="sm" icon={Download} onClick={() => void handleExportDataset()}>
                  {tr('Export Verified ML-Consented Dataset (JSON)', 'पडताळलेला ML डेटा डाउनलोड करा')}
                </Button>
              </div>
            </Card>

            <Card title={tr('Regional & Gear Breakdown (Verified)', 'विभाग व पद्धतीनुसार वितरण')}>
              <div style={{ display: 'grid', gap: 8, fontSize: 13 }}>
                <div>
                  <strong>{tr('By Region:', 'विभाग:')}</strong>{' '}
                  {Object.keys(stats.regional_distribution).length
                    ? Object.entries(stats.regional_distribution).map(([k, v]) => `${k} (${v})`).join(' · ')
                    : tr('No verified records yet', 'अद्याप पडताळलेल्या नोंदी नाहीत')}
                </div>
                <div>
                  <strong>{tr('By Method:', 'पद्धत:')}</strong>{' '}
                  {Object.keys(stats.fishing_method_distribution).length
                    ? Object.entries(stats.fishing_method_distribution).map(([k, v]) => `${k} (${v})`).join(' · ')
                    : '—'}
                </div>
                <div>
                  <strong>{tr('By Boat:', 'नौका:')}</strong>{' '}
                  {Object.keys(stats.boat_category_distribution).length
                    ? Object.entries(stats.boat_category_distribution).map(([k, v]) => `${k} (${v})`).join(' · ')
                    : '—'}
                </div>
                <div className="text-xs text-muted" style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 4 }}>
                  <ShieldAlert size={14} aria-hidden />
                  {tr(
                    'Missing observations never imply zero fishing activity; unverified or rejected submissions stay excluded.',
                    'माहिती नसणे म्हणजे शून्य मासेमारी नाही; केवळ पडताळलेल्या नोंदीच मोजल्या जातात.',
                  )}
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
