// @ts-nocheck
import { beforeEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { PreferencesProvider, usePreferences } from './preferences';

function Probe() {
  const { theme, setTheme } = usePreferences();
  return <button onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme}</button>;
}

const mount = () => render(<PreferencesProvider><Probe /></PreferencesProvider>);

describe('theme preference', () => {
  beforeEach(() => {
    cleanup();
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  it('defaults to light', () => {
    mount();
    expect(screen.getByRole('button').textContent).toBe('light');
    expect(document.documentElement.dataset.theme).toBe('light');
  });

  it('applies dark mode and remembers it', () => {
    mount();
    fireEvent.click(screen.getByRole('button'));
    expect(document.documentElement.dataset.theme).toBe('dark');
    cleanup();
    mount();
    expect(screen.getByRole('button').textContent).toBe('dark');
  });
});
