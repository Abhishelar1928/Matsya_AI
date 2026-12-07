/** Overview — Unified white-bluish NASA-styled Marine Intelligence homepage. */

import { useMemo } from 'react';
import {
  ArrowRight, CloudSun, Compass, Droplets, Fish, Map as MapIcon,
  MapPinned, ShieldCheck, Thermometer, Waves, Wind,
} from 'lucide-react';
import { Card, Metric, StatusBadge } from '../components/ui';
import { MarineMap } from '../map/MarineMap';
import { conditionsAt, useData } from '../lib/data';
import { districtLabel } from '../lib/districts';
import { fmtDate, fmtDateTime, fmtNum } from '../lib/format';
import { useLang } from '../lib/lang';
import { DISTRICT_COORDS, usePreferences } from '../lib/preferences';
import { href } from '../lib/router';
import { safetyMeta } from '../lib/status';
import { UnderwaterFishCanvas } from '../website/components/UnderwaterFishCanvas';
import { PageState } from './shared';

export function Overview() {
  return (
    <PageState>
      <OverviewContent />
    </PageState>
  );
}

function OverviewContent() {
  const { summary, forecast, oceanLayers, communityMap } = useData();
  const { mr, tr } = useLang();
  const { district, units } = usePreferences();
  const data = summary!;

  const activeDistrict = district === 'all' ? 'Mumbai' : district;
  const focus = district === 'all' ? null : DISTRICT_COORDS[district];
  const cond = conditionsAt(forecast, activeDistrict);
  const safety = safetyMeta(data.marine_safety.overall_status);

  const intelligence = useMemo(() => {
    const cells = data.predictions;
    const thr = data.metadata.decision_threshold ?? 0.25;
    let high = 0;
    let medium = 0;
    let low = 0;
    cells.forEach((c) => {
      if (c.predicted_apparent_fishing_binary === 1) high += 1;
      else if (c.predicted_apparent_fishing_probability >= thr * 0.55) medium += 1;
      else low += 1;
    });
    const denom = cells.length || 1;
    return {
      total: cells.length,
      high,
      medium,
      low,
      highPct: (high / denom) * 100,
      medPct: (medium / denom) * 100,
      lowPct: (low / denom) * 100,
    };
  }, [data]);

  const windVal = cond?.wind != null
    ? (units === 'nautical' ? fmtNum(cond.wind / 1.852, 1) : fmtNum(cond.wind, 0))
    : '—';
  const windUnit = units === 'nautical' ? 'kt' : 'km/h';

  const chlLayer = oceanLayers?.layers?.chlorophyll;
  const chlRange = chlLayer?.observed_range;
  const chlText = chlRange?.min != null && chlRange?.max != null
    ? `${chlRange.min.toFixed(2)}–${chlRange.max.toFixed(2)}`
    : chlLayer?.status === 'LIVE' ? 'VIIRS' : '—';
  const chlStamp = chlLayer?.observation_timestamp ?? chlLayer?.acquisition_date ?? null;
  const condTime = cond?.time ?? forecast?.retrieved_at ?? null;

  const thrPct = data.metadata.decision_threshold != null
    ? `${(data.metadata.decision_threshold * 100).toFixed(0)}%`
    : null;
  const modeLabel = data.metadata.prediction_mode === 'seasonal_climatology'
    ? tr('Seasonal Climatology', 'हंगामी संदर्भ')
    : tr('Daily Operational', 'दैनिक अंदाज');

  return (
    <div className="stack">
      {/* A. Welcome Section */}
      <section className="welcome-banner" aria-label={tr('Overview welcome', 'परिचय')}>
        <UnderwaterFishCanvas contained />
        <div className="welcome-banner-inner">
          <div style={{ maxWidth: 680 }}>
            <div className="welcome-eyebrow">
              {tr('ARABIAN SEA · MAHARASHTRA SECTOR', 'अरबी समुद्र · महाराष्ट्र विभाग')}
            </div>
            <h1 className="page-title" style={{ fontSize: 'clamp(1.35rem, 2.3vw, 1.8rem)' }}>
              {tr('Marine Intelligence, Simplified.', 'सागरी माहिती, सोप्या स्वरूपात.')}
            </h1>
            <p className="page-description" style={{ marginTop: 8, fontSize: 14.5 }}>
              {tr(
                'Explore fishing predictions, ocean conditions and marine safety information through MatsyaAI.',
                'मत्स्यAI द्वारे मासेमारी अंदाज, समुद्र परिस्थिती आणि सागरी सुरक्षा माहिती सहज पहा.',
              )}
            </p>
          </div>
          <StatusBadge meta={safety} mr={mr} long />
        </div>
      </section>

      {/* B. Main Interactive Maharashtra Marine Map */}
      <Card
        title={tr(
          district === 'all'
            ? 'Maharashtra Coastline Map'
            : `${districtLabel(district, mr)} Coastline Map`,
          district === 'all'
            ? 'महाराष्ट्र किनारपट्टी नकाशा'
            : `${districtLabel(district, mr)} किनारा नकाशा`,
        )}
        subtitle={tr(
          'Predicted fishing zones, coastal districts, GEBCO bathymetry, and INCOIS advisories',
          'अपेक्षित मासेमारी क्षेत्रे, सागरी जिल्हे, खोली रेषा आणि INCOIS सल्ले',
        )}
        actions={
          <a className="btn btn-secondary btn-sm" href={href('map')}>
            {tr('Full Map', 'पूर्ण नकाशा')} <ArrowRight size={14} aria-hidden />
          </a>
        }
        flush
      >
        <MarineMap data={data} oceanLayers={oceanLayers} communityMap={communityMap} mr={mr} height={470} focus={focus} flush layersCollapsed />
      </Card>

      {/* C. Marine Conditions — 4 Compact Telemetry Panels */}
      <div className="grid-kpi">
        <Metric
          label={tr('Sea Surface Temp', 'समुद्र पृष्ठभाग तापमान')}
          icon={Thermometer}
          value={fmtNum(cond?.sst)}
          unit="°C"
          sub={`${districtLabel(activeDistrict, mr)}${condTime ? ` · ${fmtDateTime(condTime)}` : ''}`}
        />
        <Metric
          label={tr('Wind Speed', 'वाऱ्याचा वेग')}
          icon={Wind}
          value={windVal}
          unit={windUnit}
          sub={condTime ? fmtDateTime(condTime) : tr('Open-Meteo Marine', 'Open-Meteo अंदाज')}
        />
        <Metric
          label={tr('Wave Height', 'लाटांची उंची')}
          icon={Waves}
          value={fmtNum(cond?.wave)}
          unit="m"
          sub={cond?.period != null ? `${tr('Period', 'कालावधी')} ${fmtNum(cond.period, 1)} s` : districtLabel(activeDistrict, mr)}
        />
        <Metric
          label={tr('Chlorophyll-a', 'क्लोरोफिल-a')}
          icon={Droplets}
          value={chlText}
          unit={chlRange ? (chlLayer?.units ?? 'mg/m³') : undefined}
          sub={chlStamp ? fmtDateTime(chlStamp) : tr('Satellite ocean color', 'उपग्रह सागरी रंग')}
        />
      </div>

      {/* D. Fishing Intelligence */}
      <Card
        title={tr('Fishing Intelligence', 'मासेमारी क्षेत्र अंदाज')}
        subtitle={
          data.metadata.seasonal_anchor_date
            ? `${modeLabel} · ${tr('Seasonal reference anchor', 'हंगामी संदर्भ')}: ${fmtDate(data.metadata.seasonal_anchor_date)}${thrPct ? ` · ${tr('Threshold', 'मर्यादा')} ≥ ${thrPct}` : ''}`
            : `${modeLabel} · ${tr('Forecast period', 'अंदाज कालावधी')}: ${fmtDateTime(data.metadata.prediction_timestamp)}${thrPct ? ` · ${tr('Threshold', 'मर्यादा')} ≥ ${thrPct}` : ''}`
        }
        actions={
          <a className="btn btn-primary btn-sm" href={href('zones')}>
            {tr('Fishing Zones', 'मासेमारी क्षेत्रे')} <ArrowRight size={14} aria-hidden />
          </a>
        }
      >
        <div className="grid-kpi">
          <div>
            <div className="text-xs text-muted">{tr('Predicted Grid Cells', 'एकूण ग्रिड क्षेत्रे')}</div>
            <div className="metric-value" style={{ marginTop: 4 }}>
              {intelligence.total} <small>({data.pfz_advisory.count} PFZ)</small>
            </div>
          </div>
          <div>
            <div className="text-xs text-muted">{tr('High Activity', 'जास्त हालचाल')}</div>
            <div className="metric-value" style={{ color: 'var(--primary)', marginTop: 4 }}>
              {intelligence.high}
            </div>
          </div>
          <div>
            <div className="text-xs text-muted">{tr('Moderate Activity', 'मध्यम हालचाल')}</div>
            <div className="metric-value" style={{ color: 'var(--accent-cyan)', marginTop: 4 }}>
              {intelligence.medium}
            </div>
          </div>
          <div>
            <div className="text-xs text-muted">{tr('Low Activity', 'कमी हालचाल')}</div>
            <div className="metric-value" style={{ color: 'var(--text-secondary)', marginTop: 4 }}>
              {intelligence.low}
            </div>
          </div>
        </div>
        <div className="intel-bar" aria-label={tr('Suitability breakdown bar', 'शक्यता विभाजन')}>
          <div style={{ width: `${intelligence.highPct}%`, background: '#1976B9' }} />
          <div style={{ width: `${intelligence.medPct}%`, background: '#49B8D5' }} />
          <div style={{ width: `${intelligence.lowPct}%`, background: '#CBDCEB' }} />
        </div>
      </Card>

      {/* E. Quick Access */}
      <Card title={tr('Quick Access', 'जलद दुवे')}>
        <div className="quick-tiles">
          <a className="quick-tile" href={href('map')}>
            <span className="quick-tile-icon"><MapIcon size={17} aria-hidden /></span>
            <span>{tr('Marine Map', 'सागरी नकाशा')}</span>
          </a>
          <a className="quick-tile" href={href('safety')}>
            <span className="quick-tile-icon"><ShieldCheck size={17} aria-hidden /></span>
            <span>{tr('Safety', 'सुरक्षा')}</span>
          </a>
          <a className="quick-tile" href={href('weather')}>
            <span className="quick-tile-icon"><CloudSun size={17} aria-hidden /></span>
            <span>{tr('Weather', 'हवामान')}</span>
          </a>
          <a className="quick-tile" href={href('districts')}>
            <span className="quick-tile-icon"><MapPinned size={17} aria-hidden /></span>
            <span>{tr('Districts', 'जिल्हे')}</span>
          </a>
          <a className="quick-tile" href={href('navigation')}>
            <span className="quick-tile-icon"><Compass size={17} aria-hidden /></span>
            <span>{tr('Navigation', 'मार्गदर्शन')}</span>
          </a>
          <a className="quick-tile" href={href('zones')}>
            <span className="quick-tile-icon"><Fish size={17} aria-hidden /></span>
            <span>{tr('Fishing Zones', 'मासेमारी क्षेत्रे')}</span>
          </a>
        </div>
      </Card>
    </div>
  );
}
