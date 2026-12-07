import { Link } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { signInRequest } from '@/api/hooks';
import { useSession } from '@/auth/session';
import { Logo } from '@/components/Logo';
import { Screen } from '@/components/Screen';
import { Banner, Button, Card, TextField } from '@/components/ui';
import { validateSignIn, type Errors } from '@/lib/validation';
import { colors, font, space } from '@/theme';

const DEMO = [
  { label: 'Host', email: 'maya@doorlist.test' },
  { label: 'Door staff', email: 'dev@doorlist.test' },
  { label: 'Guest', email: 'sam@doorlist.test' },
];

export default function SignInScreen() {
  const { signIn } = useSession();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Errors<'email' | 'password'>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    const found = validateSignIn(email, password);
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      await signIn(await signInRequest(email.trim(), password));
    } catch (e) {
      setFormError(e instanceof ApiError ? e.message : 'Something went wrong.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen edges={['top', 'bottom']}>
      <View style={styles.hero}>
        <Logo size={64} />
        <Text style={font.title}>Doorlist</Text>
        <Text style={[font.body, styles.tagline]}>
          RSVPs, a fair waitlist and quick check-in for your community events.
        </Text>
      </View>
      {formError ? <Banner tone="danger" icon="alert-circle-outline" title={formError} /> : null}
      <Card style={{ gap: space.md }}>
        <TextField
          label="Email"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
          placeholder="you@example.com"
          error={errors.email}
          testID="email"
        />
        <TextField
          label="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="password"
          error={errors.password}
          onSubmitEditing={submit}
          testID="password"
        />
        <Button title="Sign in" onPress={submit} loading={busy} testID="sign-in" />
      </Card>
      <View style={styles.center}>
        <Text style={font.small}>New here? </Text>
        <Link href="/sign-up" style={styles.link}>
          Create an account
        </Link>
      </View>
      <Card style={styles.demo}>
        <Text style={font.label}>TRY A DEMO ACCOUNT (password: doorlist-demo)</Text>
        <View style={styles.demoRow}>
          {DEMO.map((d) => (
            <Pressable
              key={d.email}
              accessibilityRole="button"
              accessibilityLabel={`Use the ${d.label.toLowerCase()} demo account`}
              onPress={() => {
                setEmail(d.email);
                setPassword('doorlist-demo');
              }}
              style={styles.demoChip}
            >
              <Text style={styles.demoText}>{d.label}</Text>
            </Pressable>
          ))}
        </View>
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { alignItems: 'center', gap: space.sm, marginTop: space.xl, marginBottom: space.md },
  tagline: { textAlign: 'center', color: colors.textMuted, maxWidth: 300 },
  center: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center' },
  link: { color: colors.primaryDark, fontWeight: '700', fontSize: 14 },
  demo: { backgroundColor: colors.surfaceAlt, gap: space.sm },
  demoRow: { flexDirection: 'row', gap: space.sm, flexWrap: 'wrap' },
  demoChip: {
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  demoText: { fontWeight: '600', color: colors.text },
});
