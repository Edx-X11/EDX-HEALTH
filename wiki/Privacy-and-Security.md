# Privacy and security

## Where your data is

In `~/RBIHealth` on your own devices, as plain text. EDX-HEALTH has no account and no server of its own, sends
nothing anywhere, and has no analytics. The only network traffic it makes is:

- the hub answering your own devices;
- `edx-health update` and the installers downloading a release from GitHub.

The phone app loads nothing from other sites: no fonts, scripts or trackers.

Deleting `~/RBIHealth` deletes everything.

## The journals aren't encrypted

Anyone who can read your files can read your health data: the journals are plain text so that you can read,
sync and back them up freely. Protect them the way you protect the rest of your home folder: disk encryption, a
locked screen, and a sync method you trust. `.rbicrate` backups are checked against damage (SHA-256), not
encrypted.

## The hub

`edx-health serve` listens on every network interface so a phone can reach it. To keep it to the computer
itself, use `edx-health serve --local`.

- **A token for other devices.** Requests from the computer itself need no token; every other device must send
  the 24-character token made on first run and kept in `~/RBIHealth/hub.json` (readable only by you).
  `edx-health serve --new-token` replaces it.
- **Not through proxies by default.** A request that arrives through a proxy (Tailscale Serve, a reverse proxy)
  is treated as another device and needs the token, even though it reaches the hub from `127.0.0.1`.
- **Websites can't post to it.** Writes must be JSON, which browsers won't send to another site without that
  site's permission, and the hub only treats a request as local when it was addressed to `localhost` or
  `127.0.0.1` by name.
- **Plain HTTP on your network.** On Wi-Fi, the hub speaks HTTP: others on the same network could see the
  traffic, including the token. On a network you don't control, use [Tailscale](https://tailscale.com/)
  (encrypted between your devices) and Tailscale Serve for HTTPS, or `--local`. Don't put the hub on the open
  internet.
- **Only its own files.** The hub serves the phone app's own nine files and the API; no other file can be requested.

## The phone app

It keeps the last state and any queued taps in that browser's storage, so they survive the page closing.
Clearing the site's data in the browser removes them (queued taps that weren't sent are lost).

## Reporting a problem

For a security problem, please email matt@etworks.xyz rather than opening a public issue.

## Not a medical device

EDX-HEALTH records what you and your devices tell it. Readings from consumer wearables can be wrong, cycle phases
are calendar estimates, and nothing here is medical advice. For anything that worries you, talk to a doctor,
nurse or pharmacist.
