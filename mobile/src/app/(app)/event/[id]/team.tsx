import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useEvent, useStaff, useStaffActions } from '@/api/hooks';
import type { StaffRole } from '@/api/types';
import { Screen } from '@/components/Screen';
import {
  Badge,
  Banner,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Segmented,
  TextField,
} from '@/components/ui';
import { colors, font, space } from '@/theme';

const roleText: Record<StaffRole, string> = {
  cohost: 'Co-host · can edit',
  door: 'Door staff · can check in',
};

export default function TeamScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const event = useEvent(id);
  const staff = useStaff(id);
  const { add, remove } = useStaffActions(id);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<StaffRole>('door');
  const [error, setError] = useState<string | undefined>();
  const isHost = event.data?.myRole === 'host';

  async function addMember() {
    setError(undefined);
    try {
      await add.mutateAsync({ email: email.trim(), role });
      setEmail('');
    } catch (e) {
      setError(e instanceof ApiError ? (e.field('email') ?? e.message) : 'Could not add them.');
    }
  }

  if (staff.isPending || event.isPending) return <Loading />;
  if (staff.isError)
    return <ErrorState message={staff.error.message} onRetry={() => void staff.refetch()} />;

  return (
    <Screen edges={[]}>
      <Card style={styles.member}>
        <View style={{ flex: 1 }}>
          <Text style={font.body}>{event.data?.host.displayName}</Text>
          <Text style={font.small}>Host</Text>
        </View>
        <Badge label="Host" tone="primary" />
      </Card>
      {staff.data.length === 0 ? (
        <EmptyState
          icon="people-circle-outline"
          title="No helpers yet"
          message="Add someone to run the door with you."
        />
      ) : (
        staff.data.map((m) => (
          <Card key={m.user.id} style={styles.member}>
            <View style={{ flex: 1 }}>
              <Text style={font.body}>{m.user.displayName}</Text>
              <Text style={font.small}>{roleText[m.role]}</Text>
            </View>
            {isHost ? (
              <Button
                title="Remove"
                variant="ghost"
                onPress={() => void remove.mutateAsync(m.user.id)}
                accessibilityLabel={`Remove ${m.user.displayName}`}
              />
            ) : null}
          </Card>
        ))
      )}
      {isHost ? (
        <Card style={{ gap: space.md, backgroundColor: colors.surfaceAlt }}>
          <Text style={font.heading}>Add a helper</Text>
          {error ? <Banner tone="danger" title={error} /> : null}
          <TextField
            label="Their Doorlist email"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            keyboardType="email-address"
          />
          <Segmented
            options={[
              { label: 'Door staff', value: 'door' },
              { label: 'Co-host', value: 'cohost' },
            ]}
            value={role}
            onChange={setRole}
          />
          <Button
            title="Add to team"
            icon="person-add-outline"
            onPress={addMember}
            loading={add.isPending}
          />
        </Card>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  member: { flexDirection: 'row', alignItems: 'center', gap: space.md },
});
