/**
 * MatsyaAI Community — Guided 4-Step Fishing Trip Submission Wizard.
 *
 * Step A: Trip Details (date, harbour, GPS/map pin, duration, method, boat category)
 * Step B: Catch Details (searchable EN/MR species picker, multiple species, explicit zero-catch, optional photo)
 * Step C: Environmental Observations (one-tap chips + clearly separated system forecast reference)
 * Step D: Review & Submit (online submission OR save offline to IndexedDB queue)
 */

import { useEffect, useMemo, useState } from 'react';
import {
  ArrowLeft, ArrowRight, Camera, Check, CloudOff, Edit2, LocateFixed, Plus, Search, Trash2, UploadCloud,
} from 'lucide-react';
import { Badge, Button, Card } from '../components/ui';
import { MAHARASHTRA_SPECIES } from '../expedition/services/speciesCatalogue';
import { conditionsAt, useData } from '../lib/data';
import { districtOf } from '../lib/districts';
import { useLang } from '../lib/lang';
import { submitCommunityTrip, updateCommunityTrip, uploadCommunityTripMedia } from './communityApi';
import { clearTripDraft, loadTripDraft, newSubmissionId, queueTripOffline, saveTripDraft } from './communityDb';
import { compressImageForUpload } from './communitySync';
import { LocationPickerMap } from './LocationPickerMap';
import type { CatchItemInput, CommunityTrip, CommunityTripPayload, QueuedTripPhoto } from './types';

export const FISHING_METHODS: { id: string; en: string; mr: string }[] = [
  { id: 'gillnet', en: 'Gillnet (जाळे / गिलनेट)', mr: 'गिलनेट (जाळे)' },
  { id: 'trawl', en: 'Trawl net', mr: 'ट्रॉल नेट' },
  { id: 'purse_seine', en: 'Purse seine (पर्ससीन)', mr: 'पर्ससीन जाळे' },
  { id: 'dolnet', en: 'Dolnet (डोल जाळे)', mr: 'डोल जाळे' },
  { id: 'hook_and_line', en: 'Hook & Line (गळ)', mr: 'गळ (हुक-लाइन)' },
  { id: 'longline', en: 'Longline', mr: 'लाँगलाइन' },
  { id: 'cast_net', en: 'Cast net', mr: 'फेक जाळे' },
  { id: 'other', en: 'Other', mr: 'इतर' },
];

export const BOAT_CATEGORIES: { id: string; en: string; mr: string }[] = [
  { id: 'motorized_small', en: 'Small Motorized (OBM)', mr: 'लहान यांत्रिक (OBM)' },
  { id: 'mechanized_trawler', en: 'Mechanized Trawler / IBM', mr: 'यांत्रिक ट्रॉलर (IBM)' },
  { id: 'non_motorized', en: 'Traditional / Non-Motorized', mr: 'पारंपारिक / विना-इंजिन' },
  { id: 'deep_sea_vessel', en: 'Deep-Sea Vessel', mr: 'खोल समुद्र नौका' },
];

interface Props {
  editingTrip?: CommunityTrip | null;
  draftScope?: string;
  onCancel: () => void;
  onSubmitted: (mode: 'online' | 'offline') => void;
}

export function TripSubmissionWizard({ editingTrip = null, draftScope = 'anon', onCancel, onSubmitted }: Props) {
  const { mr, tr } = useLang();
  const { summary, forecast } = useData();
  const landingCentres = summary?.landing_centres || [];

  const today = new Date().toISOString().slice(0, 10);
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [clientSubmissionId] = useState<string>(() => editingTrip?.client_submission_id || newSubmissionId());
  const [tripDate, setTripDate] = useState<string>(editingTrip?.trip_date || today);
  const [departureLoc, setDepartureLoc] = useState<string>(editingTrip?.departure_location || 'Ratnagiri - Mirkarwada');
  const [returnLoc, setReturnLoc] = useState<string>(editingTrip?.return_location || '');
  const [fishingLat, setFishingLat] = useState<number>(editingTrip?.fishing_latitude ?? 16.95);
  const [fishingLon, setFishingLon] = useState<number>(editingTrip?.fishing_longitude ?? 73.12);
  const [gpsSource, setGpsSource] = useState<'gps' | 'map_manual'>(editingTrip?.gps_source || 'map_manual');
  const [gpsAcc, setGpsAcc] = useState<number | null>(editingTrip?.gps_accuracy_m ?? null);
  const [depTime, setDepTime] = useState<string>(editingTrip?.departure_time ? editingTrip.departure_time.slice(0, 16) : '');
  const [retTime, setRetTime] = useState<string>(editingTrip?.return_time ? editingTrip.return_time.slice(0, 16) : '');
  const [durationHours, setDurationHours] = useState<number>(editingTrip?.fishing_duration_hours ?? 4);
  const [fishingMethod, setFishingMethod] = useState<string>(editingTrip?.fishing_method || 'gillnet');
  const [boatCategory, setBoatCategory] = useState<string>(editingTrip?.boat_category || 'motorized_small');

  // Step B: Catch details
  const [isZeroCatch, setIsZeroCatch] = useState<boolean>(editingTrip?.is_zero_catch ?? false);
  const [catches, setCatches] = useState<CatchItemInput[]>(
    editingTrip?.catches?.map((c) => ({ species_id: c.species_id, quantity_kg: c.quantity_kg, notes: c.notes })) || [],
  );
  const [speciesQuery, setSpeciesQuery] = useState('');
  const [selectedSpeciesId, setSelectedSpeciesId] = useState('pomfret_silver');
  const [catchQty, setCatchQty] = useState<string>('10');
  const [catchNotes, setCatchNotes] = useState<string>('');
  const [photos, setPhotos] = useState<QueuedTripPhoto[]>([]);

  // Step C: Environmental observations
  const [seaCond, setSeaCond] = useState<string>(editingTrip?.observation?.sea_condition || '');
  const [waterApp, setWaterApp] = useState<string>(editingTrip?.observation?.water_appearance || '');
  const [weatherCond, setWeatherCond] = useState<string>(editingTrip?.observation?.weather_condition || '');
  const [windCond, setWindCond] = useState<string>(editingTrip?.observation?.wind_condition || '');
  const [unusualObs, setUnusualObs] = useState<string>(editingTrip?.observation?.unusual_observations || '');
  const [obsNotes, setObsNotes] = useState<string>(editingTrip?.observation?.notes || '');

  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);
  const [submitBusy, setSubmitBusy] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Restore saved local draft on new submissions
  useEffect(() => {
    if (editingTrip) return;
    void loadTripDraft(draftScope).then((d) => {
      if (!d) return;
      if (d.trip_date) setTripDate(d.trip_date);
      if (d.departure_location) setDepartureLoc(d.departure_location);
      if (typeof d.fishing_latitude === 'number') setFishingLat(d.fishing_latitude);
      if (typeof d.fishing_longitude === 'number') setFishingLon(d.fishing_longitude);
      if (typeof d.fishing_duration_hours === 'number') setDurationHours(d.fishing_duration_hours);
      if (d.fishing_method) setFishingMethod(d.fishing_method);
      if (d.boat_category) setBoatCategory(d.boat_category);
      if (typeof d.is_zero_catch === 'boolean') setIsZeroCatch(d.is_zero_catch);
      if (Array.isArray(d.catches)) setCatches(d.catches);
    });
  }, [editingTrip]);

  // Auto-save draft to IndexedDB
  useEffect(() => {
    if (editingTrip) return;
    void saveTripDraft({
      trip_date: tripDate,
      departure_location: departureLoc,
      fishing_latitude: fishingLat,
      fishing_longitude: fishingLon,
      fishing_duration_hours: durationHours,
      fishing_method: fishingMethod,
      boat_category: boatCategory,
      is_zero_catch: isZeroCatch,
      catches,
    }, draftScope);
  }, [editingTrip, draftScope, tripDate, departureLoc, fishingLat, fishingLon, durationHours, fishingMethod, boatCategory, isZeroCatch, catches]);

  const nearestDistrict = useMemo(
    () => districtOf(landingCentres, fishingLat, fishingLon) || 'Ratnagiri',
    [landingCentres, fishingLat, fishingLon],
  );
  const systemEnvRef = useMemo(() => conditionsAt(forecast, nearestDistrict), [forecast, nearestDistrict]);

  const filteredSpecies = useMemo(() => {
    const q = speciesQuery.trim().toLowerCase();
    if (!q) return MAHARASHTRA_SPECIES;
    return MAHARASHTRA_SPECIES.filter(
      (s) =>
        s.en.toLowerCase().includes(q)
        || s.mr.toLowerCase().includes(q)
        || s.scientific.toLowerCase().includes(q),
    );
  }, [speciesQuery]);

  const snappedCell = useMemo(() => {
    const lb = Math.floor(fishingLat / 0.25) * 0.25;
    const nb = Math.floor(fishingLon / 0.25) * 0.25;
    return `cell_${lb.toFixed(2)}_${nb.toFixed(2)}_0.25`;
  }, [fishingLat, fishingLon]);

  const captureGps = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGpsError(tr('GPS unavailable on this device', 'या उपकरणावर GPS उपलब्ध नाही'));
      return;
    }
    setLocating(true);
    setGpsError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setFishingLat(Number(pos.coords.latitude.toFixed(5)));
        setFishingLon(Number(pos.coords.longitude.toFixed(5)));
        setGpsAcc(Number.isFinite(pos.coords.accuracy) ? Math.round(pos.coords.accuracy) : null);
        setGpsSource('gps');
        setLocating(false);
      },
      (err) => {
        setLocating(false);
        setGpsError(err.message || tr('Could not acquire GPS fix', 'GPS मिळाले नाही'));
      },
      { enableHighAccuracy: true, timeout: 12000 },
    );
  };

  const addCatchItem = () => {
    const qty = Number(catchQty);
    if (!Number.isFinite(qty) || qty <= 0) return;
    setIsZeroCatch(false);
    setCatches((prev) => {
      const existingIdx = prev.findIndex((c) => c.species_id === selectedSpeciesId);
      if (existingIdx >= 0) {
        const next = [...prev];
        next[existingIdx] = {
          ...next[existingIdx],
          quantity_kg: Number((next[existingIdx].quantity_kg + qty).toFixed(2)),
          notes: catchNotes.trim() || next[existingIdx].notes,
        };
        return next;
      }
      return [...prev, { species_id: selectedSpeciesId, quantity_kg: qty, notes: catchNotes.trim() || null }];
    });
    setCatchNotes('');
  };

  const handlePhotoSelect = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    const blob = await compressImageForUpload(file);
    setPhotos((prev) => [...prev.slice(0, 2), { name: file.name || 'catch.jpg', type: blob.type || 'image/jpeg', blob }]);
  };

  const buildPayload = (): CommunityTripPayload => ({
    client_submission_id: clientSubmissionId,
    trip_date: tripDate,
    departure_location: departureLoc.trim(),
    fishing_latitude: fishingLat,
    fishing_longitude: fishingLon,
    gps_source: gpsSource,
    gps_accuracy_m: gpsAcc,
    return_location: returnLoc.trim() || null,
    departure_time: depTime ? new Date(depTime).toISOString() : null,
    return_time: retTime ? new Date(retTime).toISOString() : null,
    fishing_duration_hours: Number(durationHours),
    fishing_method: fishingMethod,
    boat_category: boatCategory,
    is_zero_catch: isZeroCatch,
    catches: isZeroCatch ? [] : catches,
    observation: {
      sea_condition: seaCond || null,
      water_appearance: waterApp || null,
      weather_condition: weatherCond || null,
      wind_condition: windCond || null,
      unusual_observations: unusualObs.trim() || null,
      notes: obsNotes.trim() || null,
    },
    expected_version: editingTrip?.version ?? null,
    auto_env_context: systemEnvRef
      ? {
          reference_district: nearestDistrict,
          provider: 'Open-Meteo Marine (System Reference Only)',
          wave_height_m: systemEnvRef.wave ?? null,
          wind_speed_kmh: systemEnvRef.wind ?? null,
          sst_c: systemEnvRef.sst ?? null,
        }
      : null,
  });

  const handleFinalSubmit = async (preferOfflineQueue: boolean) => {
    setSubmitError(null);
    if (!isZeroCatch && catches.length === 0) {
      setSubmitError(tr('Please add at least one species catch or select Zero Catch.', 'किमान एक मासा नोंदवा किंवा "पकड नाही" निवडा.'));
      setStep(2);
      return;
    }
    if (!Number.isFinite(durationHours) || durationHours <= 0) {
      setSubmitError(tr('Duration must be greater than 0 hours.', 'कालावधी ० तासांपेक्षा जास्त हवा.'));
      setStep(1);
      return;
    }

    const payload = buildPayload();
    setSubmitBusy(true);
    try {
      const isOffline = preferOfflineQueue || (typeof navigator !== 'undefined' && navigator.onLine === false);
      if (isOffline && !editingTrip) {
        await queueTripOffline({
          client_submission_id: clientSubmissionId,
          status: 'queued',
          retry_count: 0,
          last_error: null,
          created_at: new Date().toISOString(),
          payload,
          photos,
        });
        await clearTripDraft(draftScope);
        onSubmitted('offline');
        return;
      }

      const saved = editingTrip
        ? await updateCommunityTrip(editingTrip.id, payload)
        : await submitCommunityTrip(payload);

      for (const p of photos) {
        await uploadCommunityTripMedia(saved.trip.id, p.blob, p.name);
      }
      if (!editingTrip) await clearTripDraft(draftScope);
      onSubmitted('online');
    } catch (err) {
      if (!editingTrip) {
        // Never lose a fisherman's work on transient server/network failures: queue safely!
        await queueTripOffline({
          client_submission_id: clientSubmissionId,
          status: 'queued',
          retry_count: 1,
          last_error: err instanceof Error ? err.message : 'Network error',
          created_at: new Date().toISOString(),
          payload,
          photos,
        });
        await clearTripDraft(draftScope);
        onSubmitted('offline');
        return;
      }
      setSubmitError(err instanceof Error ? err.message : tr('Submission failed', 'सबमिट अयशस्वी'));
    } finally {
      setSubmitBusy(false);
    }
  };

  return (
    <div className="stack">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h2 className="page-title" style={{ margin: 0, fontSize: 20 }}>
            {editingTrip ? tr('Edit Pending Trip', 'प्रलंबित सफर सुधारा') : tr('Record Fishing Trip', 'मासेमारी सफर नोंदवा')}
          </h2>
          <div className="text-xs text-muted">
            {tr(`Step ${step} of 4 · Draft auto-saved locally`, `टप्पा ${step} / ४ · मसुदा फोनवर सुरक्षित`)}
          </div>
        </div>
        <Button variant="ghost" size="sm" onClick={onCancel}>{tr('Back to Community', 'परत जा')}</Button>
      </div>

      {/* Step Indicator */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6 }}>
        {[
          [1, tr('Trip', 'सफर')],
          [2, tr('Catch', 'पकड')],
          [3, tr('Sea', 'समुद्र')],
          [4, tr('Review', 'तपासा')],
        ].map(([num, lbl]) => (
          <button
            key={String(num)}
            type="button"
            onClick={() => setStep(num as 1 | 2 | 3 | 4)}
            className={`btn btn-sm ${step === num ? 'btn-primary' : 'btn-secondary'}`}
            style={{ justifyContent: 'center' }}
          >
            {num}. {lbl}
          </button>
        ))}
      </div>

      {step === 1 && (
        <Card title={tr('Step A: Trip Details & Location', 'टप्पा १: सफर तपशील आणि ठिकाण')}>
          <div style={{ display: 'grid', gap: 12 }}>
            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Fishing Trip Date', 'सफरीची तारीख')}</span>
                <input className="input" type="date" max={today} value={tripDate} onChange={(e) => setTripDate(e.target.value)} />
              </label>

              <label className="field">
                <span className="field-label">{tr('Total Fishing Duration (hours)', 'एकूण मासेमारी कालावधी (तास)')}</span>
                <input
                  className="input"
                  type="number"
                  min={0.5}
                  max={168}
                  step={0.5}
                  value={durationHours}
                  onChange={(e) => setDurationHours(Number(e.target.value))}
                />
              </label>
            </div>

            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Departure Harbour / Landing Centre', 'सुटण्याचे बंदर')}</span>
                <select className="select" value={departureLoc} onChange={(e) => setDepartureLoc(e.target.value)}>
                  {landingCentres.map((lc) => (
                    <option key={lc.name} value={lc.name}>{mr && lc.name_mr ? `${lc.district} - ${lc.name_mr}` : lc.name}</option>
                  ))}
                  <option value="Custom coastal jetty">{tr('Other coastal jetty', 'इतर किनारी धक्का')}</option>
                </select>
              </label>

              <label className="field">
                <span className="field-label">{tr('Return Location (optional)', 'परतीचे बंदर (ऐच्छिक)')}</span>
                <input
                  className="input"
                  value={returnLoc}
                  onChange={(e) => setReturnLoc(e.target.value)}
                  placeholder={tr('Same as departure', 'सुटण्याच्या बंदरासारखे')}
                />
              </label>
            </div>

            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Fishing Method / Gear', 'मासेमारी पद्धत / जाळे')}</span>
                <select className="select" value={fishingMethod} onChange={(e) => setFishingMethod(e.target.value)}>
                  {FISHING_METHODS.map((m) => (
                    <option key={m.id} value={m.id}>{mr ? m.mr : m.en}</option>
                  ))}
                </select>
              </label>

              <label className="field">
                <span className="field-label">{tr('Boat Category', 'नौकेचा प्रकार')}</span>
                <select className="select" value={boatCategory} onChange={(e) => setBoatCategory(e.target.value)}>
                  {BOAT_CATEGORIES.map((b) => (
                    <option key={b.id} value={b.id}>{mr ? b.mr : b.en}</option>
                  ))}
                </select>
              </label>
            </div>

            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Departure Time (optional)', 'सुटण्याची वेळ (ऐच्छिक)')}</span>
                <input className="input" type="datetime-local" value={depTime} onChange={(e) => setDepTime(e.target.value)} />
              </label>
              <label className="field">
                <span className="field-label">{tr('Return Time (optional)', 'परतीची वेळ (ऐच्छिक)')}</span>
                <input className="input" type="datetime-local" value={retTime} onChange={(e) => setRetTime(e.target.value)} />
              </label>
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <div className="field-label">{tr('Fishing Location (Tap Map or Capture GPS)', 'मासेमारी ठिकाण (नकाशावर स्पर्श करा किंवा GPS घ्या)')}</div>
                  <div className="text-xs text-muted kbd-coord">
                    {fishingLat.toFixed(4)}° N, {fishingLon.toFixed(4)}° E · {snappedCell} ({gpsSource === 'gps' ? 'GPS' : tr('Map', 'नकाशा')})
                  </div>
                </div>
                <Button type="button" variant="secondary" size="sm" icon={LocateFixed} onClick={captureGps} disabled={locating}>
                  {locating ? tr('Locating…', 'शोधत आहे…') : tr('Use GPS', 'GPS वापरा')}
                </Button>
              </div>
              {gpsError && <div className="text-xs" style={{ color: 'var(--danger)', marginBottom: 6 }}>{gpsError}</div>}
              <LocationPickerMap
                latitude={fishingLat}
                longitude={fishingLon}
                onSelect={(lat, lon, src) => { setFishingLat(lat); setFishingLon(lon); setGpsSource(src); setGpsAcc(null); }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <Button type="button" variant="primary" onClick={() => setStep(2)}>
                {tr('Next: Catch Details', 'पुढे: पकड तपशील')} <ArrowRight size={14} aria-hidden />
              </Button>
            </div>
          </div>
        </Card>
      )}

      {step === 2 && (
        <Card title={tr('Step B: Catch Details', 'टप्पा २: मासे पकड तपशील')}>
          <div style={{ display: 'grid', gap: 14 }}>
            <label
              style={{
                display: 'flex',
                gap: 10,
                alignItems: 'flex-start',
                padding: 12,
                borderRadius: 8,
                border: isZeroCatch ? '2px solid var(--primary)' : '1px solid var(--border)',
                background: isZeroCatch ? 'var(--primary-subtle)' : 'var(--surface-muted)',
                cursor: 'pointer',
              }}
            >
              <input
                type="checkbox"
                checked={isZeroCatch}
                onChange={(e) => setIsZeroCatch(e.target.checked)}
                style={{ marginTop: 3 }}
              />
              <div>
                <div className="fw-600" style={{ fontSize: 14 }}>
                  {tr('Unsuccessful trip / Zero catch (0 kg)', 'मासे पकडले नाहीत / शून्य पकड (0 kg)')}
                </div>
                <div className="text-xs text-muted">
                  {tr(
                    'Recording trips with zero catch prevents model bias and earns the exact same contribution points as positive catches.',
                    'शून्य पकडीची नोंद मॉडेलचा अंदाज अचूक ठेवण्यास मदत करते आणि यासही समान योगदान गुण मिळतात.',
                  )}
                </div>
              </div>
            </label>

            {!isZeroCatch && (
              <>
                <div className="input-with-icon">
                  <Search aria-hidden />
                  <input
                    className="input"
                    value={speciesQuery}
                    onChange={(e) => setSpeciesQuery(e.target.value)}
                    placeholder={tr('Search species in English, Marathi, or scientific name…', 'माशाचे नाव शोधा (मराठी / English)…')}
                    aria-label={tr('Search fish species', 'माशाची जात शोधा')}
                  />
                </div>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">{tr('Select Species', 'माशाची जात निवडा')}</span>
                    <select className="select" value={selectedSpeciesId} onChange={(e) => setSelectedSpeciesId(e.target.value)}>
                      {filteredSpecies.map((s) => (
                        <option key={s.id} value={s.id}>{mr ? `${s.mr} · ${s.en}` : `${s.en} (${s.mr})`}</option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    <span className="field-label">{tr('Quantity (kg)', 'वजन (किलो)')}</span>
                    <input className="input" type="number" min={0.5} step={0.5} value={catchQty} onChange={(e) => setCatchQty(e.target.value)} />
                  </label>
                </div>

                <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
                  <label className="field" style={{ flex: 1, minWidth: 200 }}>
                    <span className="field-label">{tr('Species notes (optional)', 'टीप (ऐच्छिक)')}</span>
                    <input className="input" value={catchNotes} onChange={(e) => setCatchNotes(e.target.value)} placeholder={tr('e.g. juvenile size, morning haul', 'उदा. सकाळची फेरी')} />
                  </label>
                  <Button type="button" variant="secondary" icon={Plus} onClick={addCatchItem}>
                    {tr('Add Species', 'जात जोडा')}
                  </Button>
                </div>

                {catches.length > 0 && (
                  <div style={{ display: 'grid', gap: 6 }}>
                    <div className="text-xs fw-600 text-muted">{tr('Added Species', 'नोंदवलेले मासे')} ({catches.length})</div>
                    {catches.map((c, idx) => {
                      const sp = MAHARASHTRA_SPECIES.find((s) => s.id === c.species_id);
                      return (
                        <div
                          key={`${c.species_id}-${idx}`}
                          style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 6 }}
                        >
                          <div>
                            <div className="fw-600" style={{ fontSize: 13.5 }}>
                              {sp ? (mr ? `${sp.mr} (${sp.en})` : `${sp.en} · ${sp.mr}`) : c.species_id}
                            </div>
                            {c.notes && <div className="text-xs text-muted">{c.notes}</div>}
                          </div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                            <span className="num fw-600">{c.quantity_kg} kg</span>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              icon={Trash2}
                              aria-label={tr('Remove species', 'काढा')}
                              onClick={() => setCatches((prev) => prev.filter((_, i) => i !== idx))}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </>
            )}

            <div style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
              <label className="field-label" style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                <Camera size={14} aria-hidden />
                {tr('Optional Catch / Sea Photograph (private, max 5 MB)', 'ऐच्छिक फोटो (खाजगी, कमाल 5 MB)')}
              </label>
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => void handlePhotoSelect(e.target.files)} />
              {photos.length > 0 && (
                <div className="text-xs text-muted" style={{ marginTop: 6 }}>
                  {photos.map((p) => `${p.name} (${(p.blob.size / 1024).toFixed(0)} KB)`).join(', ')}
                </div>
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <Button type="button" variant="secondary" icon={ArrowLeft} onClick={() => setStep(1)}>{tr('Back', 'मागे')}</Button>
              <Button type="button" variant="primary" onClick={() => setStep(3)}>
                {tr('Next: Observations', 'पुढे: समुद्र निरीक्षणे')} <ArrowRight size={14} aria-hidden />
              </Button>
            </div>
          </div>
        </Card>
      )}

      {step === 3 && (
        <Card title={tr('Step C: Environmental Observations (Optional)', 'टप्पा ३: समुद्र व हवामान निरीक्षणे (ऐच्छिक)')}>
          <div style={{ display: 'grid', gap: 12 }}>
            {systemEnvRef && (
              <div style={{ padding: 10, borderRadius: 8, background: 'var(--surface-muted)', border: '1px solid var(--border)', fontSize: 12.5 }}>
                <div className="fw-600">{tr(`Auto-retrieved System Forecast (${nearestDistrict})`, `स्वयंचलित प्रणाली संदर्भ (${nearestDistrict})`)}</div>
                <div className="text-muted">
                  {tr(
                    `Wave ${systemEnvRef.wave ?? '—'} m · Wind ${systemEnvRef.wind ?? '—'} km/h · SST ${systemEnvRef.sst ?? '—'} °C — stored strictly as system reference, never as fisherman-reported data.`,
                    `लाटा ${systemEnvRef.wave ?? '—'} मी · वारा ${systemEnvRef.wind ?? '—'} किमी/तास · तापमान ${systemEnvRef.sst ?? '—'} °C (केवळ प्रणाली संदर्भ).`,
                  )}
                </div>
              </div>
            )}

            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Sea Condition', 'समुद्राची स्थिती')}</span>
                <select className="select" value={seaCond} onChange={(e) => setSeaCond(e.target.value)}>
                  <option value="">{tr('Select if observed', 'निवडा')}</option>
                  <option value="calm">{tr('Calm', 'शांत')}</option>
                  <option value="moderate">{tr('Moderate', 'मध्यम')}</option>
                  <option value="rough">{tr('Rough', 'खवळलेला')}</option>
                </select>
              </label>

              <label className="field">
                <span className="field-label">{tr('Water Appearance', 'पाण्याचा रंग / अवस्था')}</span>
                <select className="select" value={waterApp} onChange={(e) => setWaterApp(e.target.value)}>
                  <option value="">{tr('Select if observed', 'निवडा')}</option>
                  <option value="clear_blue">{tr('Clear Blue', 'स्वच्छ निळे')}</option>
                  <option value="green_plankton">{tr('Greenish / Plankton-rich', 'हिरवट / प्लवंकयुक्त')}</option>
                  <option value="turbid_muddy">{tr('Turbid / Muddy', 'गढूळ')}</option>
                </select>
              </label>
            </div>

            <div className="grid-2">
              <label className="field">
                <span className="field-label">{tr('Weather', 'हवामान')}</span>
                <select className="select" value={weatherCond} onChange={(e) => setWeatherCond(e.target.value)}>
                  <option value="">{tr('Select if observed', 'निवडा')}</option>
                  <option value="clear">{tr('Clear', 'स्वच्छ')}</option>
                  <option value="overcast">{tr('Cloudy / Overcast', 'ढगाळ')}</option>
                  <option value="rain_squall">{tr('Rain / Squall', 'पाऊस / वादळ')}</option>
                </select>
              </label>

              <label className="field">
                <span className="field-label">{tr('Wind', 'वारा')}</span>
                <select className="select" value={windCond} onChange={(e) => setWindCond(e.target.value)}>
                  <option value="">{tr('Select if observed', 'निवडा')}</option>
                  <option value="light">{tr('Light Breeze', 'मंद वारा')}</option>
                  <option value="moderate">{tr('Moderate Wind', 'मध्यम वारा')}</option>
                  <option value="strong">{tr('Strong Gusts', 'जोरदार वारा')}</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span className="field-label">{tr('Unusual Observations (algal bloom, jellyfishes, current shift)', 'विशेष निरीक्षणे')}</span>
              <input className="input" value={unusualObs} onChange={(e) => setUnusualObs(e.target.value)} />
            </label>

            <label className="field">
              <span className="field-label">{tr('Additional Trip Notes', 'इतर नोंदी')}</span>
              <textarea className="input" rows={2} value={obsNotes} onChange={(e) => setObsNotes(e.target.value)} />
            </label>

            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <Button type="button" variant="secondary" icon={ArrowLeft} onClick={() => setStep(2)}>{tr('Back', 'मागे')}</Button>
              <Button type="button" variant="primary" onClick={() => setStep(4)}>
                {tr('Next: Review & Submit', 'पुढे: तपासा व सबमिट करा')} <ArrowRight size={14} aria-hidden />
              </Button>
            </div>
          </div>
        </Card>
      )}

      {step === 4 && (
        <Card title={tr('Step D: Review Summary & Submit', 'टप्पा ४: सर्व माहिती तपासा')}>
          <div style={{ display: 'grid', gap: 12 }}>
            <dl className="kv">
              <dt>{tr('Trip Date & Duration', 'तारीख आणि कालावधी')}</dt>
              <dd>{tripDate} · {durationHours} h</dd>
              <dt>{tr('Harbour & Coordinates', 'बंदर व स्थान')}</dt>
              <dd>{departureLoc} · {fishingLat.toFixed(4)}° N, {fishingLon.toFixed(4)}° E ({snappedCell})</dd>
              <dt>{tr('Method & Boat', 'पद्धत आणि नौका')}</dt>
              <dd>{fishingMethod} · {boatCategory}</dd>
              <dt>{tr('Catch', 'पकड')}</dt>
              <dd>
                {isZeroCatch
                  ? <Badge tone="info">{tr('Zero Catch (0 kg)', 'शून्य पकड (0 kg)')}</Badge>
                  : catches.map((c) => `${c.species_id}: ${c.quantity_kg} kg`).join(', ') || '—'}
              </dd>
              <dt>{tr('Photos Attached', 'फोटो')}</dt>
              <dd>{photos.length}</dd>
            </dl>

            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <Button type="button" variant="ghost" size="sm" icon={Edit2} onClick={() => setStep(1)}>{tr('Edit Trip', 'सफर बदला')}</Button>
              <Button type="button" variant="ghost" size="sm" icon={Edit2} onClick={() => setStep(2)}>{tr('Edit Catch', 'पकड बदला')}</Button>
              <Button type="button" variant="ghost" size="sm" icon={Edit2} onClick={() => setStep(3)}>{tr('Edit Observations', 'निरीक्षणे बदला')}</Button>
            </div>

            {submitError && (
              <div role="alert" style={{ color: 'var(--danger)', background: 'var(--danger-bg)', padding: '8px 10px', borderRadius: 6, fontSize: 13 }}>
                {submitError}
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <Button type="button" variant="secondary" icon={ArrowLeft} onClick={() => setStep(3)}>{tr('Back', 'मागे')}</Button>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {!editingTrip && (
                  <Button type="button" variant="secondary" icon={CloudOff} disabled={submitBusy} onClick={() => void handleFinalSubmit(true)}>
                    {tr('Save Offline to Queue', 'ऑफलाइन जतन करा')}
                  </Button>
                )}
                <Button type="button" variant="primary" icon={editingTrip ? Check : UploadCloud} disabled={submitBusy} onClick={() => void handleFinalSubmit(false)}>
                  {submitBusy ? tr('Submitting…', 'सबमिट होत आहे…') : editingTrip ? tr('Save Changes', 'बदल जतन करा') : tr('Submit Trip', 'सफर सबमिट करा')}
                </Button>
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
