/** Full interactive Marine Map. Supports URL ?lat=..&lon=.. or topbar district selection. */

import { PageHeader } from '../components/ui';
import { MarineMap } from '../map/MarineMap';
import { useData } from '../lib/data';
import { districtLabel } from '../lib/districts';
import { useLang } from '../lib/lang';
import { DISTRICT_COORDS, usePreferences } from '../lib/preferences';
import type { Location } from '../lib/router';
import { PageState } from './shared';

export function MapPage({ loc }: { loc: Location }) {
  return <PageState><Content loc={loc} /></PageState>;
}

function Content({ loc }: { loc: Location }) {
  const { summary, oceanLayers, communityMap } = useData();
  const { mr, tr } = useLang();
  const { district } = usePreferences();

  const lat = Number(loc.params.get('lat'));
  const lon = Number(loc.params.get('lon'));
  const urlFocus = Number.isFinite(lat) && Number.isFinite(lon) && lat && lon ? { lat, lon, zoom: 9 } : null;
  const focus = urlFocus ?? (district !== 'all' ? DISTRICT_COORDS[district] : null);

  return (
    <div className="stack">
      <PageHeader
        title={tr('Marine Map', 'सागरी नकाशा')}
        description={
          district === 'all'
            ? tr('Maharashtra coast fishing zones, bathymetry, and location details', 'महाराष्ट्र किनारा मासेमारी क्षेत्रे, खोली आणि स्थान माहिती')
            : `${districtLabel(district, mr)} · ${tr('Select a zone or point for details', 'तपशीलासाठी ग्रिड किंवा बिंदू निवडा')}`
        }
      />
      <MarineMap
        data={summary!}
        oceanLayers={oceanLayers}
        communityMap={communityMap}
        mr={mr}
        height="max(480px, calc(100vh - 210px))"
        focus={focus}
      />
    </div>
  );
}
