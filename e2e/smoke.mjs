/**
 * Browser smoke test: drives the real Expo web build against the real API at a
 * phone-sized viewport and fails on any console error or uncaught exception.
 *
 * Needs a freshly seeded API (python manage.py seed_demo --reset) on API_URL and
 * the web build served on WEB_URL. SCREENSHOTS=1 also writes docs/screenshots/*.png.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const WEB_URL = process.env.WEB_URL ?? 'http://localhost:8080';
const API_URL = process.env.API_URL ?? 'http://localhost:8000';
const SHOTS = process.env.SCREENSHOTS === '1';
const here = path.dirname(fileURLToPath(import.meta.url));
const shotDir = path.resolve(here, '../docs/screenshots');
const PASSWORD = 'doorlist-demo';

const errors = [];
// The duplicate-scan step expects one 409 from the API; the browser logs it as a console error.
let expectedConflicts = 0;
const step = (name) => console.log(`• ${name}`);
// Tabs stay mounted on web, so only match what is actually on screen.
const seen = (page, text) => page.getByText(text).filter({ visible: true }).first();

async function api(pathname, { token, method = 'GET', body } = {}) {
  const res = await fetch(`${API_URL}/api/v1${pathname}`, {
    method,
    headers: {
      'content-type': 'application/json',
      ...(token ? { authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`${method} ${pathname} → ${res.status}`);
  return res.json();
}

async function shot(page, name) {
  if (!SHOTS) return;
  fs.mkdirSync(shotDir, { recursive: true });
  await page.waitForTimeout(400); // let fonts/icons settle
  await page.screenshot({ path: path.join(shotDir, `${name}.png`) });
}

async function signIn(page, email) {
  await page.goto(`${WEB_URL}/sign-in`);
  await page.getByTestId('email').fill(email);
  await page.getByTestId('password').fill(PASSWORD);
  await page.getByTestId('sign-in').click();
  await page.getByText('What’s happening around you').or(page.getByText("What's happening around you")).waitFor();
}

async function signOut(page) {
  await page.goto(`${WEB_URL}/profile`);
  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.getByTestId('sign-in').waitFor();
}

const browser = await chromium.launch(
  process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {},
);
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: SHOTS ? 2 : 1,
  isMobile: true,
  hasTouch: true,
});
const page = await context.newPage();
page.on('console', (msg) => {
  if (msg.type() !== 'error') return;
  if (expectedConflicts > 0 && /status of 409/.test(msg.text())) {
    expectedConflicts -= 1;
    return;
  }
  errors.push(`console: ${msg.text()}`);
});
page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));

try {
  // ---------------------------------------------------------------- guest
  step('sign-in screen renders');
  await page.goto(`${WEB_URL}/`);
  await page.getByTestId('sign-in').waitFor();
  await page.getByRole('button', { name: 'Use the guest demo account' }).click();
  await shot(page, 'sign-in');

  step('guest signs in and sees upcoming events');
  await page.getByTestId('sign-in').click();
  await seen(page, 'Jalan Mawar Street Party').waitFor();
  await shot(page, 'discover');

  step('guest RSVPs with a plus-one');
  await seen(page, "Kids' Coding Club Open Day").click();
  await page.getByTestId('rsvp').waitFor();
  await page.getByRole('button', { name: 'More plus-ones' }).click();
  await page.getByTestId('rsvp').click();
  await page.getByText('You’re in! See you there.').or(page.getByText("You're in! See you there.")).waitFor();
  await page.getByTestId('my-ticket').waitFor();
  await shot(page, 'event-ticket');

  step('waitlist position is shown for a full event');
  await page.goto(`${WEB_URL}/tickets`);
  await seen(page, 'Sunday Park Run & Kopi').waitFor();
  await seen(page, '2nd in line').waitFor();
  await shot(page, 'tickets');

  step('unlisted event opens with its invite code');
  await page.goto(`${WEB_URL}/discover`);
  await page.getByTestId('invite-code').fill('desa-agm7');
  await page.getByTestId('open-code').click();
  await seen(page, "Residents' Association AGM").waitFor();
  await page.getByTestId('rsvp').click();
  await page.getByTestId('my-ticket').waitFor();
  await signOut(page);

  // ----------------------------------------------------------- door staff
  step('door staff checks a guest in by ticket code');
  const sam = await api('/auth/login', {
    method: 'POST',
    body: { email: 'sam@doorlist.test', password: PASSWORD },
  });
  const tickets = await api('/me/rsvps', { token: sam.access });
  const party = tickets.find((t) => t.event.title === 'Jalan Mawar Street Party');
  if (!party) throw new Error('seeded street-party ticket missing');

  await signIn(page, 'dev@doorlist.test');
  await page.goto(`${WEB_URL}/hosting`);
  await seen(page, 'Jalan Mawar Street Party').click();
  await page.getByTestId('open-door').click();
  const typed = `${party.ticketCode.slice(0, 3)}-${party.ticketCode.slice(3)}`.toLowerCase();
  await page.getByTestId('ticket-code').fill(typed);
  await page.getByTestId('check-in').click();
  await page.getByText('Sam Lee is in').waitFor();
  await shot(page, 'door-check-in');

  step('a second scan is flagged');
  expectedConflicts = 1;
  await page.getByTestId('ticket-code').fill(party.ticketCode);
  await page.getByTestId('check-in').click();
  await page.getByText('Sam Lee is already in').waitFor();

  step('guest list shows arrivals and the waitlist');
  await page.goto(`${WEB_URL}/event/${party.event.id}/guests`);
  await page.getByTestId('guest-counts').waitFor();
  await seen(page, 'Sam Lee').waitFor();
  await shot(page, 'guest-list');
  await page.goto(`${WEB_URL}/discover`);
  await signOut(page);

  // ----------------------------------------------------------------- host
  step('host sees their events and creates a new one');
  await signIn(page, 'maya@doorlist.test');
  await page.goto(`${WEB_URL}/hosting`);
  await seen(page, 'Sunday Park Run & Kopi').waitFor();
  await shot(page, 'hosting');
  await page.getByTestId('new-event').click();
  await page.getByTestId('event-title').fill('Lantern Walk by the Lake');
  await page.getByTestId('event-venue').fill('Taman Tasik Permaisuri, north gate');
  await page.getByTestId('event-capacity').fill('25');
  await shot(page, 'new-event');
  await page.getByTestId('event-submit').click();
  await page.getByTestId('invite-code-value').waitFor();
  await seen(page, 'Lantern Walk by the Lake').waitFor();
  await shot(page, 'host-event');

  if (errors.length) throw new Error(`Browser reported errors:\n${errors.join('\n')}`);
  console.log('✓ smoke test passed with no console errors');
} catch (err) {
  await page.screenshot({ path: path.join(here, 'failure.png') }).catch(() => {});
  console.error(err);
  if (errors.length) console.error(errors.join('\n'));
  process.exitCode = 1;
} finally {
  await browser.close();
}
