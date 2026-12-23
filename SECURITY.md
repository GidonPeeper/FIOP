# Security

## Report a problem

Please do not open a public issue. Report it privately on GitHub:
**Security → Report a vulnerability** on this repository. We aim to reply
within 7 days.

Examples of what to report:

- someone can read data, keys or statements they should not see;
- someone can sign in without the password, or get past the login limit;
- the app can be made to trade, move money or write to a broker account;
- another website can make changes in a running copy.

Include the steps to reproduce it and your version (Settings → Version and
updates). Do not send real account data or keys: use made-up ones.

Fixes go into the newest version only.

## What the app protects against

**Someone else opening your copy**

- Without a password the app answers only a browser on the same computer.
  From another device, in Docker, on Render or behind a proxy or tunnel it
  shows nothing until a password is set (`DASHBOARD_PASSWORD`).
  `ALLOW_NO_PASSWORD=1` switches that off, for a copy that something else
  guards: see [HOSTING.md](HOSTING.md).
- After five wrong passwords a browser waits: one minute, then two, four, up
  to an hour. Browsers the app has not seen before share 20 wrong tries in 15
  minutes and 100 a day.
- A login ends after a day without use, after a week at most, and at once
  when you sign out. The login cookie is signed with a key worked out from
  `DASHBOARD_SECRET` and cannot be read by scripts. Over https it is marked
  for https only.

**Other websites open in your browser**

- A change sent from a page of another site is refused.
- Without a password the app answers only when opened by a local address or
  name. Other names go in `ALLOWED_HOSTS`.
- Every answer carries safety headers. Pages cannot be framed, and they load
  scripts, styles, images and data from the app's own address only.
- Names and links that come from statements, brokers and news are shown as
  text.

**Other users of your computer** (Mac and Linux)

- The data folder and the files the app writes in it can be read by your own
  user only. On Windows the app sets no permissions itself.

**The copy saved in the cloud** (only with `GITHUB_TOKEN`, see
[DEPLOY_RENDER.md](DEPLOY_RENDER.md))

- It is encrypted before it leaves the app, with a key worked out from
  `DASHBOARD_SECRET` (or `DATA_KEY` if set) in 600,000 rounds.
- It is saved to a private repository only. The app asks GitHub first and
  saves nothing when the repository is public or cannot be checked.

**Your broker accounts**

- The app has no code to trade or move money. With a read-only key it also
  holds nothing that could.
- The Trade Republic sign-in is not read-only. It is off unless you set
  `TR_SIGNIN=1`, and it is kept in memory only.
- The browser gets a saved key back only as dots and, for a long key, its
  last four characters.

**What the app is built from**

- Every Python package is pinned to one version with a checksum, the build
  workflows name each action by its commit, and the Docker image names its
  base by its checksum.
- In Docker the app runs as an ordinary user.

## What it does not protect against

- **Someone who can use your computer account**, or a program running as
  you. On your own computer the data folder is not encrypted: your keys and
  statements are plain files. So is a downloaded backup.
- **A tampered download.** The installers are not signed by Apple or
  Microsoft. From the release after 0.3.1 you can compare a download with
  `SHA256SUMS.txt` on the release page. That shows the file is the one on
  the page, not who built it.
- **A weak password or a short secret.** The waits slow guessing down; they
  do not make a short password safe. The cloud copy is as strong as your
  `DASHBOARD_SECRET`: use 40 or more random characters (the app warns under
  32).
- **A key that can trade.** The app cannot check that a key is read-only.
  Tick only the read permissions at your broker.
- **Plain http.** Over Wi-Fi without https or Tailscale, others on the
  network can read your password and your numbers.
- **The host.** On Render, the server holds your data and settings while it
  runs. GitHub holds the encrypted copy.
- **The services the app talks to.** See
  [What leaves your computer](README.md#what-leaves-your-computer).
- **A script that gets into a page.** The pages use inline scripts, so the
  safety headers would not stop it. The app relies on showing outside text
  as text.

There is one login per copy and no second factor.
