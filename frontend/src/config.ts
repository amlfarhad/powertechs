/**
 * Configuration for Dynamic PowerTechsOS
 */

export const API_CONFIG = {
  baseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
} as const;

/**
 * Color tokens for Recharts and other visualizations.
 * Matches the warm cream/teal palette of the design system.
 */
export const COLOR_TOKENS = {
  // Glass/overlay colors
  rgbaWhite05: 'rgba(255,255,255,0.05)',
  rgbaWhite15: 'rgba(255,255,255,0.15)',
  rgbaGold30: 'rgba(166,114,50,0.3)',
  rgbaTealSoftByValue: (value: number) => `rgba(26,107,90,${Math.min(Math.abs(value) / 100, 0.15)})`,
  rgbaRedSoftByValue: (value: number) => `rgba(161,64,52,${Math.min(Math.abs(value) / 100, 0.15)})`,
  rgbaBorderSoft: 'rgba(0,0,0,0.04)',
  
  // Chart grid/axis colors (light theme)
  rgbaGridLine: 'rgba(0,0,0,0.04)',
  rgbaAxisLine: 'rgba(0,0,0,0.08)',
  rgbaReferenceLine: 'rgba(0,0,0,0.12)',
  rgbaTooltipBg: 'rgba(255,255,255,0.95)',
  rgbaTooltipBorder: 'rgba(0,0,0,0.08)',
  
  // Text colors (matching CSS variables)
  hexSlate400: '#9a9a9a', // --ink-4
  hexSlate500: '#6b6b6b', // --ink-3
  hexTextStrong: '#1c1c1c', // --ink
  hexTextMuted: '#9a9a9a', // --ink-4
  
  // Accent colors (matching CSS variables)
  hexTeal400: '#1a6b5a', // --teal
  hexGold500: '#a67232', // --gold
  hexRed500: '#a14034', // --red
  hexOrange500: '#c46210', // --orange
  hexGreen500: '#2a7c5f', // --green
  hexIndigo500: '#3a6ea5', // --indigo
  hexPurple500: '#6b5b95', // --purple
} as const;

/**
 * Caveat flag colors for policy overlay charts.
 */
export const CAVEAT_COLORS: Record<string, string> = {
  'Robust Growth': COLOR_TOKENS.hexTeal400,
  'Policy-Sensitive Growth': COLOR_TOKENS.hexGold500,
  'Policy-Sensitive Decline': COLOR_TOKENS.hexOrange500,
  'Robust Decline': COLOR_TOKENS.hexRed500,
  'Mixed Signal': COLOR_TOKENS.hexPurple500,
};

/**
 * UI dimension limits for charts and components.
 */
export const UI_LIMITS = {
  defaultTaskCardPadding: 28,
  chartMinHeight: 400,
  chartMediumHeight: 380,
  chartCompactHeight: 200,
  skillLabelMaxLength: 28,
  tooltipMaxWidth: 320,
  yAxisWideWidth: 220,
} as const;

/**
 * Sector display configuration.
 */
export const SECTORS = ['Construction', 'Energy', 'Transportation'] as const;
export type Sector = typeof SECTORS[number];

export function toApiSector(value?: string | null): string | undefined {
  if (!value) return undefined;
  const normalized = value.trim().toLowerCase();
  if (normalized === 'transportation') return 'transport';
  return normalized;
}

export function toDisplaySector(value?: string | null): Sector | undefined {
  if (!value) return undefined;
  const normalized = value.trim().toLowerCase();
  if (normalized === 'construction') return 'Construction';
  if (normalized === 'energy') return 'Energy';
  if (normalized === 'transport' || normalized === 'transportation') return 'Transportation';
  return undefined;
}

/**
 * Time horizon labels.
 */
export const TIME_HORIZONS = {
  near: { label: 'Near-term', range: '2025-2027' },
  mid: { label: 'Mid-term', range: '2027-2030' },
  far: { label: 'Long-term', range: '2030-2035' },
} as const;
