import { Platform, type TextStyle } from 'react-native';

/** Paper, ink and a warm "door" orange; teal means "you're in", amber means "waiting". */
export const colors = {
  bg: '#F6F3EE',
  surface: '#FFFFFF',
  surfaceAlt: '#FBF8F3',
  text: '#1E1B2E',
  textMuted: '#6B6578',
  border: '#E6E0D6',
  primary: '#D9480F',
  primaryDark: '#A83A10',
  primarySoft: '#FDE8DC',
  success: '#1F6F5C',
  successSoft: '#DDF1EA',
  warn: '#9A6212',
  warnSoft: '#FBF0D9',
  danger: '#B3261E',
  dangerSoft: '#FBE4E2',
  ink: '#1E1B2E',
  onPrimary: '#FFFFFF',
};

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 };
export const radius = { sm: 8, md: 12, lg: 18, pill: 999 };

const mono = Platform.select({
  ios: 'Menlo',
  android: 'monospace',
  default: 'ui-monospace, Menlo, monospace',
});

export const font: Record<string, TextStyle> = {
  title: { fontSize: 26, fontWeight: '800', color: colors.text, letterSpacing: -0.4 },
  heading: { fontSize: 18, fontWeight: '700', color: colors.text },
  body: { fontSize: 15, color: colors.text, lineHeight: 21 },
  small: { fontSize: 13, color: colors.textMuted, lineHeight: 18 },
  label: { fontSize: 13, fontWeight: '600', color: colors.textMuted, letterSpacing: 0.2 },
  code: { fontFamily: mono, fontSize: 28, fontWeight: '700', letterSpacing: 4, color: colors.text },
};
