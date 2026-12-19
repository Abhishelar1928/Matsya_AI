/**
 * MatsyaAI Community — Simple Bilingual Contributor Sign In & Registration.
 */

import { useState, type FormEvent } from 'react';
import { ShieldCheck, UserPlus, LogIn } from 'lucide-react';
import { Card, Button } from '../components/ui';
import { DISTRICTS, districtLabel } from '../lib/districts';
import { useLang } from '../lib/lang';
import { loginContributor, registerContributor } from './communityApi';
import type { CommunityUser } from './types';

interface Props {
  onAuthenticated: (user: CommunityUser) => void;
}

export function CommunityAuth({ onAuthenticated }: Props) {
  const { mr, tr } = useLang();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [homeDistrict, setHomeDistrict] = useState('Ratnagiri');
  const [consentCollection, setConsentCollection] = useState(true);
  const [consentMl, setConsentMl] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === 'login') {
        const res = await loginContributor(username.trim(), password);
        onAuthenticated(res.user);
      } else {
        if (!consentCollection) {
          throw new Error(tr(
            'Data collection consent is required to submit community observations.',
            'माहिती नोंदवण्यासाठी डेटा संकलन संमती आवश्यक आहे.',
          ));
        }
        const res = await registerContributor({
          username: username.trim(),
          password,
          display_name: displayName.trim() || username.trim(),
          home_district: homeDistrict,
          preferred_language: mr ? 'mr' : 'en',
          consent_data_collection: consentCollection,
          consent_ml_training: consentMl,
        });
        onAuthenticated(res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : tr('Authentication failed', 'प्रवेश अयशस्वी'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ maxWidth: 520, margin: '0 auto', width: '100%' }}>
      <Card
        title={tr('MatsyaAI Community Network', 'मत्स्यAI समुदाय नेटवर्क')}
        subtitle={tr(
          'Sign in or register as a Maharashtra coastal contributor to log fishing trips and help improve marine intelligence.',
          'महाराष्ट्र किनारी योगदानकर्ता म्हणून प्रवेश करा आणि मासेमारी सफरी नोंदवा.',
        )}
      >
        <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
          <Button
            type="button"
            variant={mode === 'login' ? 'primary' : 'secondary'}
            size="sm"
            icon={LogIn}
            onClick={() => { setMode('login'); setError(null); }}
          >
            {tr('Sign in', 'लॉगिन')}
          </Button>
          <Button
            type="button"
            variant={mode === 'register' ? 'primary' : 'secondary'}
            size="sm"
            icon={UserPlus}
            onClick={() => { setMode('register'); setError(null); }}
          >
            {tr('Register contributor', 'नवीन नोंदणी')}
          </Button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 12 }}>
          <label className="field">
            <span className="field-label">{tr('Username', 'वापरकर्ता नाव')}</span>
            <input
              className="input"
              required
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. ramesh_ratnagiri"
            />
          </label>

          {mode === 'register' && (
            <>
              <label className="field">
                <span className="field-label">{tr('Full / Boat Display Name', 'नाव / नौकेचे नाव')}</span>
                <input
                  className="input"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder={tr('e.g. Ramesh Koli', 'उदा. रमेश कोळी')}
                />
              </label>

              <label className="field">
                <span className="field-label">{tr('Home Coastal District', 'मूळ सागरी जिल्हा')}</span>
                <select
                  className="select"
                  value={homeDistrict}
                  onChange={(e) => setHomeDistrict(e.target.value)}
                >
                  {DISTRICTS.map((d) => (
                    <option key={d} value={d}>{districtLabel(d, mr)}</option>
                  ))}
                </select>
              </label>
            </>
          )}

          <label className="field">
            <span className="field-label">{tr('Password (min 6 characters)', 'पासवर्ड (किमान ६ अक्षरे)')}</span>
            <input
              className="input"
              type="password"
              required
              minLength={6}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {mode === 'register' && (
            <div style={{ display: 'grid', gap: 8, padding: 10, background: 'var(--surface-muted)', borderRadius: 8, border: '1px solid var(--border)' }}>
              <div className="text-xs fw-600" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={14} aria-hidden />
                {tr('Privacy & Consent', 'गोपनीयता आणि संमती')}
              </div>
              <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13 }}>
                <input
                  type="checkbox"
                  checked={consentCollection}
                  onChange={(e) => {
                    setConsentCollection(e.target.checked);
                    if (!e.target.checked) setConsentMl(false);
                  }}
                />
                <span>
                  {tr(
                    'I consent to securely storing my trip details. Exact GPS coordinates stay private and are never shown publicly.',
                    'माझी सफर माहिती सुरक्षित ठेवण्यास मी संमती देतो. अचूक GPS ठिकाण कधीही सार्वजनिक केले जाणार नाही.',
                  )}
                </span>
              </label>
              <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: 13 }}>
                <input
                  type="checkbox"
                  checked={consentMl}
                  disabled={!consentCollection}
                  onChange={(e) => setConsentMl(e.target.checked)}
                />
                <span>
                  {tr(
                    'I allow verified, anonymized observations to be evaluated in MatsyaAI research models.',
                    'पडताळलेली माहिती मत्स्यAI संशोधन मॉडेल्स सुधारण्यासाठी वापरण्यास माझी संमती आहे.',
                  )}
                </span>
              </label>
            </div>
          )}

          {error && (
            <div role="alert" style={{ color: 'var(--danger)', background: 'var(--danger-bg)', padding: '8px 10px', borderRadius: 6, fontSize: 13 }}>
              {error}
            </div>
          )}

          <Button type="submit" variant="primary" disabled={busy}>
            {busy
              ? tr('Please wait…', 'कृपया थांबा…')
              : mode === 'login'
                ? tr('Sign in to Community', 'समुदाय खात्यात प्रवेश करा')
                : tr('Create Contributor Account', 'योगदानकर्ता खाते तयार करा')}
          </Button>
        </form>
      </Card>
    </div>
  );
}
