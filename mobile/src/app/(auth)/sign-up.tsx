import { Link } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { signUpRequest } from '@/api/hooks';
import { useSession } from '@/auth/session';
import { Logo } from '@/components/Logo';
import { Screen } from '@/components/Screen';
import { Banner, Button, Card, TextField } from '@/components/ui';
import { validateSignUp, type Errors } from '@/lib/validation';
import { colors, font, space } from '@/theme';

type Field = 'displayName' | 'email' | 'password';

export default function SignUpScreen() {
  const { signIn } = useSession();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Errors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    const found = validateSignUp(name, email, password);
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      await signIn(await signUpRequest(name.trim(), email.trim(), password));
    } catch (e) {
      if (e instanceof ApiError && Object.keys(e.fields).length) {
        setErrors({
          displayName: e.field('displayName'),
          email: e.field('email'),
          password: e.field('password'),
        });
      } else {
        setFormError(e instanceof ApiError ? e.message : 'Something went wrong.');
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen edges={['top', 'bottom']}>
      <View style={styles.hero}>
        <Logo size={48} />
        <Text style={font.title}>Create your account</Text>
        <Text style={[font.small, { textAlign: 'center' }]}>
          One account to host, help at the door, or RSVP.
        </Text>
      </View>
      {formError ? <Banner tone="danger" icon="alert-circle-outline" title={formError} /> : null}
      <Card style={{ gap: space.md }}>
        <TextField
          label="Your name"
          value={name}
          onChangeText={setName}
          autoComplete="name"
          placeholder="How hosts will see you"
          error={errors.displayName}
          testID="name"
        />
        <TextField
          label="Email"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
          error={errors.email}
          testID="email"
        />
        <TextField
          label="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="new-password"
          hint="At least 8 characters; avoid common passwords."
          error={errors.password}
          testID="password"
        />
        <Button title="Create account" onPress={submit} loading={busy} testID="sign-up" />
      </Card>
      <View style={styles.center}>
        <Text style={font.small}>Already have an account? </Text>
        <Link href="/sign-in" style={styles.link}>
          Sign in
        </Link>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { alignItems: 'center', gap: space.sm, marginTop: space.xl, marginBottom: space.md },
  center: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center' },
  link: { color: colors.primaryDark, fontWeight: '700', fontSize: 14 },
});
