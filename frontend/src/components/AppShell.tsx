/**
 * Unified Application Shell: collapsible navy sidebar (Monitor / Conditions / At sea),
 * mobile drawer, and top header with page title, district selector, sync status, and settings.
 */

import { useEffect, useState, type ReactNode } from 'react';
import {
  ChevronDown, ChevronRight, CloudSun, Compass, Fish, LayoutDashboard,
  Map as MapIcon, MapPinned, Menu, Moon, RefreshCw, Settings, ShieldCheck, Sun, Users, WifiOff,
  type LucideIcon,
} from 'lucide-react';
import { href, type RouteId } from '../lib/router';
import { useLang } from '../lib/lang';
import { useData } from '../lib/data';
import { DISTRICTS, districtLabel } from '../lib/districts';
import { usePreferences, type DistrictFilter } from '../lib/preferences';
import { fmtTime } from '../lib/format';
import { useOnline } from '../expedition/components/ExpeditionMode';
import { MatsyaLogo } from '../website/components/MatsyaLogo';
import { Badge, Button } from './ui';

interface NavItem { id: RouteId; icon: LucideIcon; label: [string, string] }

const NAV_GROUPS: { key: 'monitor' | 'conditions' | 'atsea'; section: [string, string]; items: NavItem[] }[] = [
  {
    key: 'monitor',
    section: ['Monitor', 'निरीक्षण'],
    items: [
      { id: 'overview', icon: LayoutDashboard, label: ['Overview', 'आढावा'] },
      { id: 'map', icon: MapIcon, label: ['Marine Map', 'सागरी नकाशा'] },
      { id: 'zones', icon: Fish, label: ['Fishing Zones', 'मासेमारी क्षेत्रे'] },
      { id: 'community', icon: Users, label: ['Community', 'समुदाय'] },
    ],
  },
  {
    key: 'conditions',
    section: ['Conditions', 'परिस्थिती'],
    items: [
      { id: 'safety', icon: ShieldCheck, label: ['Safety', 'सुरक्षा'] },
      { id: 'weather', icon: CloudSun, label: ['Weather', 'हवामान'] },
      { id: 'districts', icon: MapPinned, label: ['Districts', 'जिल्हे'] },
    ],
  },
  {
    key: 'atsea',
    section: ['At sea', 'समुद्रात'],
    items: [{ id: 'navigation', icon: Compass, label: ['Navigation', 'मार्गदर्शन'] }],
  },
];

const MOBILE: { id: RouteId; label: [string, string] }[] = [
  { id: 'overview', label: ['Overview', 'आढावा'] },
  { id: 'map', label: ['Map', 'नकाशा'] },
  { id: 'zones', label: ['Zones', 'क्षेत्रे'] },
  { id: 'community', label: ['Community', 'समुदाय'] },
  { id: 'navigation', label: ['Navigate', 'मार्ग'] },
];

const ALL = NAV_GROUPS.flatMap((g) => g.items);

export function AppShell({ route, children }: { route: RouteId; children: ReactNode }) {
  const { mr, toggle, tr } = useLang();
  const { summary, loading, refresh, lastUpdated } = useData();
  const { district, setDistrict, units, setUnits, theme, setTheme } = usePreferences();
  const online = useOnline();

  const [drawer, setDrawer] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    monitor: true,
    conditions: true,
    atsea: true,
  });

  useEffect(() => {
    setDrawer(false);
    setSettingsOpen(false);
  }, [route]);

  const current = ALL.find((i) => i.id === route) ?? ALL[0];
  const dataStatus = summary?.metadata.data_freshness_status;

  const toggleGroup = (key: string) => {
    setOpenGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className={`shell${drawer ? ' drawer-open' : ''}`}>
      <aside className="sidebar" aria-label={tr('Main navigation', 'मुख्य मेनू')}>
        <a
          className="brand"
          href={href('home')}
          style={{ textDecoration: 'none', color: 'inherit', paddingBottom: 14, borderBottom: '1px solid var(--nav-line)' }}
        >
          <MatsyaLogo size={32} />
        </a>

        <nav style={{ marginTop: 6 }}>
          {NAV_GROUPS.map((group) => {
            const expanded = openGroups[group.key] !== false;
            return (
              <div key={group.key}>
                <button
                  type="button"
                  className="nav-group-toggle"
                  onClick={() => toggleGroup(group.key)}
                  aria-expanded={expanded}
                >
                  <span>{group.section[mr ? 1 : 0]}</span>
                  {expanded ? <ChevronDown size={14} aria-hidden /> : <ChevronRight size={14} aria-hidden />}
                </button>
                {expanded &&
                  group.items.map((item) => (
                    <a
                      key={item.id}
                      className="nav-link"
                      href={href(item.id)}
                      aria-current={route === item.id ? 'page' : undefined}
                    >
                      <item.icon aria-hidden />
                      {item.label[mr ? 1 : 0]}
                    </a>
                  ))}
              </div>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <span>{tr('Maharashtra Coast · India', 'महाराष्ट्र किनारा · भारत')}</span>
          <span>{tr('INCOIS · IMD · NOAA · Open-Meteo', 'INCOIS · IMD · NOAA · Open-Meteo')}</span>
        </div>
      </aside>

      <div className="backdrop" onClick={() => setDrawer(false)} aria-hidden />

      <div className="main">
        <header className="topbar">
          <Button
            variant="ghost"
            icon={Menu}
            className="menu-btn"
            onClick={() => setDrawer(true)}
            aria-label={tr('Open menu', 'मेनू उघडा')}
          />

          <div className="brand-compact">
            <MatsyaLogo size={26} />
          </div>

          <div className="topbar-title">
            <strong>{current.label[mr ? 1 : 0]}</strong>
          </div>

          <div className="topbar-spacer" />

          <label htmlFor="header-district-select" className="sr-only">
            {tr('Select coastal district', 'जिल्हा निवडा')}
          </label>
          <select
            id="header-district-select"
            className="topbar-district"
            value={district}
            onChange={(e) => setDistrict(e.target.value as DistrictFilter)}
          >
            <option value="all">{tr('All Maharashtra', 'संपूर्ण महाराष्ट्र')}</option>
            {DISTRICTS.map((d) => (
              <option key={d} value={d}>{districtLabel(d, mr)}</option>
            ))}
          </select>

          {!online ? (
            <Badge tone="neutral" icon={WifiOff}>{tr('Offline', 'ऑफलाइन')}</Badge>
          ) : (
            <span className="hide-sm">
              <Badge tone={dataStatus === 'LIVE' ? 'success' : 'info'}>
                {lastUpdated ? `${tr('Synced', 'सिंक')} ${fmtTime(lastUpdated)}` : tr('Syncing…', 'सिंक होत आहे…')}
              </Badge>
            </span>
          )}

          <Button
            variant="ghost"
            icon={RefreshCw}
            onClick={refresh}
            disabled={loading}
            aria-label={tr('Refresh data', 'डेटा रीफ्रेश करा')}
            className="hide-sm"
          />

          <Button
            variant="ghost"
            icon={theme === 'dark' ? Sun : Moon}
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            aria-label={theme === 'dark' ? tr('Switch to light mode', 'लाइट मोड वापरा') : tr('Switch to dark mode', 'डार्क मोड वापरा')}
            className="hide-sm"
          />

          <div className="settings-wrap">
            <Button
              variant="secondary"
              size="sm"
              icon={Settings}
              onClick={() => setSettingsOpen((o) => !o)}
              aria-expanded={settingsOpen}
              aria-label={tr('User settings', 'सेटिंग्ज')}
            >
              <span className="hide-sm">{tr('Settings', 'सेटिंग्ज')}</span>
            </Button>

            {settingsOpen && (
              <div className="settings-popover" role="dialog" aria-label={tr('User settings', 'सेटिंग्ज')}>
                <div>
                  <div className="text-xs text-muted" style={{ marginBottom: 6 }}>
                    {tr('Language', 'भाषा')}
                  </div>
                  <Button variant="secondary" size="sm" block onClick={toggle}>
                    {mr ? 'Switch to English' : 'मराठी मध्ये पहा'}
                  </Button>
                </div>
                <div>
                  <div className="text-xs text-muted" style={{ marginBottom: 6 }}>
                    {tr('Appearance', 'स्वरूप')}
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                    <Button variant={theme === 'light' ? 'primary' : 'secondary'} size="sm" icon={Sun} aria-pressed={theme === 'light'} onClick={() => setTheme('light')}>
                      {tr('Light', 'लाइट')}
                    </Button>
                    <Button variant={theme === 'dark' ? 'primary' : 'secondary'} size="sm" icon={Moon} aria-pressed={theme === 'dark'} onClick={() => setTheme('dark')}>
                      {tr('Dark', 'डार्क')}
                    </Button>
                  </div>
                </div>
                <div>
                  <div className="text-xs text-muted" style={{ marginBottom: 6 }}>
                    {tr('Distance & Speed Units', 'अंतर आणि वेग एकके')}
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                    <Button
                      variant={units === 'metric' ? 'primary' : 'secondary'}
                      size="sm"
                      onClick={() => setUnits('metric')}
                    >
                      km · km/h
                    </Button>
                    <Button
                      variant={units === 'nautical' ? 'primary' : 'secondary'}
                      size="sm"
                      onClick={() => setUnits('nautical')}
                    >
                      nm · kt
                    </Button>
                  </div>
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="content" id="main">{children}</main>
      </div>

      <nav className="mobile-nav" aria-label={tr('Quick navigation', 'जलद मेनू')}>
        {MOBILE.map(({ id, label }) => {
          const item = ALL.find((i) => i.id === id)!;
          return (
            <a key={id} href={href(id)} aria-current={route === id ? 'page' : undefined}>
              <item.icon aria-hidden />
              <span>{label[mr ? 1 : 0]}</span>
            </a>
          );
        })}
      </nav>
    </div>
  );
}
