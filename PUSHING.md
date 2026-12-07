# Publishing this repository to GitHub

This repository was built and committed locally, without a GitHub account connected, so
every commit is authored by the placeholder identity **Your Name &lt;you@example.com&gt;** and
links point at `YOUR-USERNAME`. The steps below make the history yours, push it, and make
the commits count on your contribution graph.

> Tip: if you connect GitHub to Claude (claude.ai → Settings → Connectors), future daily
> apps are published automatically with your identity.

## 1. Set your real identity for this repository

Use the email GitHub knows you by. The privacy-friendly choice is your GitHub *noreply*
address, shown at <https://github.com/settings/emails> (it looks like
`12345678+your-username@users.noreply.github.com`).

```bash
cd doorlist
git config user.name  "Your Real Name"
git config user.email "12345678+your-username@users.noreply.github.com"
```

## 2. Rewrite the author on every commit

This replaces the placeholder author and committer on all commits (it's safe here because
nothing has been pushed yet):

```bash
git rebase --root --exec "git commit --amend --reset-author --no-edit"
git log --format='%h %an <%ae> %s' | head   # check
```

On Windows, run this in Git Bash. If the rebase stops, fix the problem and run
`git rebase --continue`.

## 3. Move the release tag to the rewritten commit

Rewriting changes commit hashes, so the `v0.1.0` tag still points at the old one:

```bash
git tag -d v0.1.0
git tag -a v0.1.0 -m "Doorlist 0.1.0"
```

## 4. Replace the placeholder username

```bash
# macOS / Linux / Git Bash (GNU sed; on macOS use: sed -i '' ...)
grep -rl "YOUR-USERNAME" --exclude-dir=node_modules --exclude-dir=.git . \
  | xargs sed -i "s/YOUR-USERNAME/your-username/g"
git commit -am "docs: point links at my GitHub account"
git tag -f -a v0.1.0 -m "Doorlist 0.1.0"
```

This fixes the CI badge, changelog links and security-advisory links.

## 5. Create the GitHub repository and push

Create an **empty** repository called `doorlist` at <https://github.com/new> (no README,
license or .gitignore, since they're already here), then:

```bash
git remote add origin https://github.com/your-username/doorlist.git
git push -u origin main --follow-tags
```

Or with the GitHub CLI:

```bash
gh repo create your-username/doorlist --public --source . --push \
  --description "Event RSVPs with a fair waitlist and fast door check-in, as an Expo app with a Django API"
git push --tags
```

The CI workflow starts on the first push; watch it under the repository's **Actions** tab.

## Why the email matters (contribution graph)

GitHub counts a commit on your profile only when **the commit's author email is one of the
verified emails on your account** (your noreply address always qualifies) and the commit is
on the default branch of a repository you own or contribute to. Commits made as
`you@example.com` would show up under an unknown user and wouldn't count, which is why
step 2 rewrites them. Commit dates are left as they were.

## Afterwards

- Add topics on GitHub (for example `expo`, `react-native`, `django`, `postgresql`,
  `event-management`, `rsvp`).
- Turn on Dependabot alerts and private vulnerability reporting under **Settings → Code
  security**.
- Optional: protect `main` and require the CI checks to pass before merging.
