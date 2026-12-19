/** Overview — the safety answer first, then readings, map, forecast and data sources. */

import { useMemo } from 'react';
import {
  ArrowRight, CloudSun, Compass, Fish, Map as MapIcon,
  MapPinned, ShieldCheck, Thermometer, Waves, Wind,
} from 'lucide-react';
import { TimeSeriesChart } from '../components/charts';
import { Card, StatusBadge } from '../components/ui';
import { MarineMap } from '../map/MarineMap';
import { conditionsAt, hourIndexNow, useData } from '../lib/data';
import { DISTRICTS, districtLabel } from '../lib/districts';
import { fmtDate, fmtDateTime, fmtNum, fmtTime } from '../lib/format';
import { useLang } from '../lib/lang';
import { activityTier } from '../lib/predictionMetrics';
import { DISTRICT_COORDS, usePreferences } from '../lib/preferences';
import { href } from '../lib/router';
import { freshnessMeta, safetyMeta } from '../lib/status';
import { PageState } from './shared';

const KMH_PER_KNOT = 1.852;

export function Overview() {
  return (
    <PageState>
      <OverviewContent />
    </PageState>
  );
}

function OverviewContent() {
  const { summary, forecast, warnings, oceanLayers, communityMap } = useData();
  const { mr, tr } = useLang();
  const { district, units } = usePreferences();
  const data = summary!;

  const activeDistrict = district === 'all' ? 'Mumbai' : district;
  const focus = district === 'all' ? null : DISTRICT_COORDS[district];
  const cond = conditionsAt(forecast, activeDistrict);

  const status = data.marine_safety.overall_status;
  const safety = safetyMeta(status);
  const confirmed = status === 'SAFE_CONFIRMED';
  const headline = confirmed
    ? tr('No marine warnings for the Maharashtra coast', 'महाराष्ट्र किनाऱ्यासाठी कोणताही सागरी इशारा नाही')
    : safety.label[mr ? 1 : 0];
  // Without a current bulletin, a "valid until" date would read as reassurance.
  const validUntil = status === 'NO_WARNING_DATA' ? null : warnings?.valid_until;

  const nautical = units === 'nautical';
  const windUnit = nautical ? 'kt' : 'km/h';
  const toWind = (v: number | null | undefined) => (v == null ? null : nautical ? v / KMH_PER_KNOT : v);

  const activity = useMemo(() => {
    const n = { high: 0, moderate: 0, low: 0 };
    data.predictions.forEach((c) => {
      const tier = activityTier(c);
      n[tier === 'high' || tier === 'moderate' ? tier : 'low'] += 1;
    });
    return n;
  }, [data.predictions]);
  const totalCells = data.predictions.length || 1;

  const hourly = forecast?.districts.find((d) => d.district === activeDistrict)?.hourly;
  const start = hourly ? hourIndexNow(hourly.time) : -1;
  const windTimes = hourly && start >= 0 ? hourly.time.slice(start, start + 25) : [];
  const windValues = hourly && start >= 0 ? hourly.wind_speed_kmh.slice(start, start + 25).map(toWind) : [];

  const chl = oceanLayers?.layers?.chlorophyll;
  const chlRange = chl?.observed_range;
  const chlStamp = chl?.observation_timestamp ?? chl?.acquisition_date ?? null;
  const threshold = data.metadata.decision_threshold;

  const readings = [
    { icon: Waves, label: tr('Wave height', 'लाटांची उंची'), value: fmtNum(cond?.wave), unit: 'm' },
    { icon: Wind, label: tr('Wind', 'वारा'), value: fmtNum(toWind(cond?.wind), 0), unit: windUnit },
    { icon: Wind, label: tr('Gusts', 'झोत'), value: fmtNum(toWind(cond?.gust), 0), unit: windUnit },
    { icon: Thermometer, label: tr('Sea temperature', 'समुद्राचे तापमान'), value: fmtNum(cond?.sst), unit: '°C' },
  ];

  const stats: { n: number; label: string; color: string; opacity?: number }[] = [
    { n: activity.high, label: tr('High', 'जास्त'), color: 'var(--map-high)' },
    { n: activity.moderate, label: tr('Moderate', 'मध्यम'), color: 'var(--map-moderate)', opacity: 0.75 },
    { n: activity.low, label: tr('Low', 'कमी'), color: 'var(--map-low)', opacity: 0.5 },
    { n: data.pfz_advisory.count, label: tr('INCOIS zones', 'INCOIS क्षेत्रे'), color: 'var(--pfz)' },
  ];

  const fresh = data.source_freshness;
  const sources = [
    { name: 'INCOIS PFZ', status: fresh?.incois_pfz?.status },
    { name: 'IMD Mumbai', status: fresh?.imd_marine_warnings?.status },
    { name: 'Open-Meteo', status: fresh?.open_meteo_marine?.status },
    { name: 'Global Fishing Watch', status: fresh?.global_fishing_watch?.status },
  ];

  const links = [
    { route: 'map' as const, icon: MapIcon, label: tr('Marine map', 'सागरी नकाशा') },
    { route: 'safety' as const, icon: ShieldCheck, label: tr('Safety', 'सुरक्षा') },
    { route: 'weather' as const, icon: CloudSun, label: tr('Weather', 'हवामान') },
    { route: 'districts' as const, icon: MapPinned, label: tr('Districts', 'जिल्हे') },
    { route: 'navigation' as const, icon: Compass, label: tr('Navigation', 'मार्गदर्शन') },
    { route: 'zones' as const, icon: Fish, label: tr('Fishing zones', 'मासेमारी क्षेत्रे') },
  ];

  return (
    <div className="stack">
      <div className="overview-top">
        <div className="overview-lead">
          <section className="overview-answer">
            <StatusBadge meta={safety} mr={mr} long={confirmed} />
            <h1>{headline}</h1>
            <p>
              {safety.description[mr ? 1 : 0]}{' '}
              {validUntil && `${tr('Bulletin valid until', 'पत्रक वैध:')} ${fmtDate(validUntil)}. `}
              {tr('Check again before you leave.', 'निघण्यापूर्वी पुन्हा तपासा.')}
            </p>
          </section>

          <section>
            <h2 className="overview-section-title">
              {districtLabel(activeDistrict, mr)}{cond && ` · ${fmtTime(cond.time)}`}
            </h2>
            <div className="card readings">
              {readings.map((r) => (
                <div key={r.label}>
                  <div className="metric-label"><r.icon aria-hidden />{r.label}</div>
                  <div className="metric-value">{r.value}<small>{r.unit}</small></div>
                </div>
              ))}
            </div>
          </section>

          <Card
            title={tr('Wind over the next 24 hours', 'पुढील २४ तासांतील वारा')}
            actions={<a className="btn btn-ghost btn-sm" href={href('weather')}>{tr('Full forecast', 'पूर्ण अंदाज')} <ArrowRight size={14} aria-hidden /></a>}
          >
            {windTimes.length > 0 ? (
              <TimeSeriesChart
                times={windTimes}
                series={[{ id: 'wind', label: tr('Wind', 'वारा'), color: 'var(--series-1)', values: windValues }]}
                unit={windUnit}
                digits={0}
                height={190}
                nowMarker={false}
                ariaLabel={tr('Wind speed, next 24 hours', 'वाऱ्याचा वेग, पुढील २४ तास')}
              />
            ) : (
              <p className="text-muted">{tr('Wind forecast is unavailable.', 'वाऱ्याचा अंदाज उपलब्ध नाही.')}</p>
            )}
          </Card>
        </div>

        <Card
          className="card-fill"
          title={district === 'all' ? tr('Maharashtra coast', 'महाराष्ट्र किनारा') : `${districtLabel(district, mr)} ${tr('coast', 'किनारा')}`}
          actions={<a className="btn btn-ghost btn-sm" href={href('map')}>{tr('Full map', 'पूर्ण नकाशा')} <ArrowRight size={14} aria-hidden /></a>}
          flush
        >
          <MarineMap data={data} oceanLayers={oceanLayers} communityMap={communityMap} mr={mr} height={560} focus={focus} flush layersCollapsed />
        </Card>
      </div>

      <div className="grid-2">
        <Card className="card-fill" title={tr('Conditions by district', 'जिल्हानिहाय परिस्थिती')} flush>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{tr('District', 'जिल्हा')}</th>
                  <th className="right">{tr('Wave', 'लाटा')}, m</th>
                  <th className="right">{tr('Wind', 'वारा')}, {windUnit}</th>
                  <th className="right">{tr('Sea', 'समुद्र')}, °C</th>
                </tr>
              </thead>
              <tbody>
                {DISTRICTS.map((d) => {
                  const c = conditionsAt(forecast, d);
                  return (
                    <tr key={d} className={d === activeDistrict ? 'selected' : undefined}>
                      <td className="strong">{districtLabel(d, mr)}</td>
                      <td className="right">{fmtNum(c?.wave)}</td>
                      <td className="right">{fmtNum(toWind(c?.wind), 0)}</td>
                      <td className="right">{fmtNum(c?.sst)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>

        <div className="stack">
          <Card
            title={tr('Predicted fishing activity', 'अपेक्षित मासेमारी हालचाल')}
            actions={<a className="btn btn-ghost btn-sm" href={href('zones')}>{tr('Fishing zones', 'मासेमारी क्षेत्रे')} <ArrowRight size={14} aria-hidden /></a>}
          >
            <div className="intel-bar" role="img" aria-label={tr('Share of sea areas by predicted activity', 'अपेक्षित हालचालीनुसार क्षेत्रांचे प्रमाण')}>
              {stats.slice(0, 3).map((s) => (
                <div key={s.label} style={{ width: `${(s.n / totalCells) * 100}%`, background: s.color, opacity: s.opacity }} />
              ))}
            </div>
            <div className="activity-stats">
              {stats.map((s) => (
                <div key={s.label}>
                  <div className="metric-value">{s.n}</div>
                  <div className="text-sm text-muted">
                    <span className="legend-swatch" style={{ background: s.color, opacity: s.opacity }} aria-hidden />{s.label}
                  </div>
                </div>
              ))}
            </div>
            <p className="text-sm text-muted">
              {tr('Sea areas at each level.', 'प्रत्येक पातळीतील सागरी क्षेत्रे.')}{' '}
              {data.metadata.prediction_mode === 'seasonal_climatology' && data.metadata.seasonal_anchor_date
                ? `${tr('Seasonal estimate, reference date', 'हंगामी अंदाज, संदर्भ दिनांक')} ${fmtDate(data.metadata.seasonal_anchor_date)}.`
                : `${tr('Forecast made', 'अंदाज वेळ')} ${fmtDateTime(data.metadata.prediction_timestamp)}.`}{' '}
              {threshold != null && `${tr('High means at least', 'जास्त म्हणजे किमान')} ${(threshold * 100).toFixed(0)}%. `}
              {tr('This predicts fishing activity, not a guaranteed catch.', 'हा हालचालीचा अंदाज आहे, मासे मिळण्याची हमी नाही.')}
            </p>
            {chlRange?.min != null && chlRange?.max != null && (
              <p className="text-sm text-muted" style={{ marginTop: 6 }}>
                {tr('Chlorophyll-a', 'क्लोरोफिल-a')}: {chlRange.min.toFixed(2)}–{chlRange.max.toFixed(2)} {(chl?.units ?? 'mg/m³').replace('mg m^-3', 'mg/m³')}
                {chlStamp && ` · ${fmtDate(chlStamp)}`}
              </p>
            )}
          </Card>

          <Card title={tr('Data sources', 'माहितीचे स्रोत')}>
            <dl className="source-list">
              {sources.map((s) => (
                <div key={s.name}>
                  <dt>{s.name}</dt>
                  <dd><StatusBadge meta={freshnessMeta(s.status)} mr={mr} /></dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>
      </div>

      <nav className="quick-tiles" aria-label={tr('Quick access', 'जलद दुवे')}>
        {links.map((l) => (
          <a key={l.route} className="quick-tile" href={href(l.route)}>
            <span className="quick-tile-icon"><l.icon size={17} aria-hidden /></span>
            <span>{l.label}</span>
          </a>
        ))}
      </nav>
    </div>
  );
}
