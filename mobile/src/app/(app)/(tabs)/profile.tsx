import { StyleSheet, Text, View } from 'react-native';
import { API_URL } from '@/api/client';
import { useCurrentUser, useSession } from '@/auth/session';
import { Logo } from '@/components/Logo';
import { Screen } from '@/components/Screen';
import { Button, Card } from '@/components/ui';
import { colors, font, space } from '@/theme';

export default function ProfileScreen() {
  const user = useCurrentUser();
  const { signOut } = useSession();
  const initials = user.displayName
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <Screen title="Profile">
      <Card style={styles.me}>
        <View style={styles.avatar}>
          <Text style={styles.initials}>{initials}</Text>
        </View>
        <View style={{ flex: 1 }}>
          <Text style={font.heading}>{user.displayName}</Text>
          <Text style={font.small}>{user.email}</Text>
        </View>
      </Card>
      <Card>
        <Text style={font.heading}>How Doorlist works</Text>
        <Text style={font.body}>
          • RSVP and you get a seat if your whole party fits.{'\n'}• Otherwise you join the waitlist
          and move up automatically when someone cancels — first come, first served.{'\n'}• Show
          your ticket code at the door; check-in opens two hours before the start.
        </Text>
      </Card>
      <Button
        title="Sign out"
        variant="danger"
        icon="log-out-outline"
        onPress={() => void signOut()}
      />
      <View style={styles.footer}>
        <Logo size={28} showName />
        <Text style={font.small}>v0.1.0 · API {API_URL.replace(/^https?:\/\//, '')}</Text>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  me: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  avatar: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  initials: { fontSize: 18, fontWeight: '800', color: colors.primaryDark },
  footer: { alignItems: 'center', gap: space.sm, marginTop: space.xl },
});
