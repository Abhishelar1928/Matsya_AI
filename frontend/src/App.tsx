/**
 * MatsyaAI Maharashtra — application root.
 * `#/` serves the minimal full-screen video homepage; `#/overview` and platform
 * routes render inside the unified white/blue AppShell.
 */

import './App.css';
import { AppShell } from './components/AppShell';
import { DataProvider } from './lib/data';
import { LangProvider } from './lib/lang';
import { PreferencesProvider } from './lib/preferences';
import { useLocation } from './lib/router';
import { Districts } from './pages/Districts';
import { FishingZones } from './pages/FishingZones';
import { HomePage } from './pages/HomePage';
import { MapPage } from './pages/MapPage';
import { Navigation } from './pages/Navigation';
import { Overview } from './pages/Overview';
import { Safety } from './pages/Safety';
import { Weather } from './pages/Weather';
import { Community } from './pages/Community';

function Routed() {
  const loc = useLocation();
  if (loc.route === 'home') {
    return <HomePage />;
  }

  let page;
  switch (loc.route) {
    case 'zones': page = <FishingZones loc={loc} />; break;
    case 'map': page = <MapPage loc={loc} />; break;
    case 'safety': page = <Safety />; break;
    case 'weather': page = <Weather loc={loc} />; break;
    case 'navigation': page = <Navigation loc={loc} />; break;
    case 'districts': page = <Districts />; break;
    case 'community': page = <Community loc={loc} />; break;
    default: page = <Overview />;
  }
  return <AppShell route={loc.route}>{page}</AppShell>;
}

function App() {
  return (
    <LangProvider>
      <PreferencesProvider>
        <DataProvider>
          <Routed />
        </DataProvider>
      </PreferencesProvider>
    </LangProvider>
  );
}

export default App;
