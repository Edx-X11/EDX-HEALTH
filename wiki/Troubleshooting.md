# Troubleshooting

## Installing

**"Couldn't download the release's checksums."** There may be no release yet, or GitHub isn't reachable. Check
[the releases page](https://github.com/Edx-X11/EDX-HEALTH/releases).

**`edx-health: command not found`.** `~/.local/bin` isn't on your PATH. Add it (the installer prints the line), or
run `~/.local/bin/edx-health`. On Windows, open a new terminal after installing.

**"… needs RBIScript (and Java 21)".** The desktop window and most commands run on
[RBIScript](https://script.etworks.xyz/). Install Java 21, then run the installer again. `edx-health serve`,
`url` and `widget` need only Python.

**`rbis doctor`** checks the RBIScript setup itself.

## The phone app

**The phone can't open the address.** The phone and computer must be on the same network (or both on Tailscale),
and the computer's firewall must allow port 8420. With ufw:

```sh
sudo ufw allow from 192.168.0.0/16 to any port 8420 proto tcp
```

Check the hub is running, on the computer: `curl http://localhost:8420/api/status`.

**"This hub needs its token."** Open the full address from `edx-health url` again. A new token
(`--new-token`) signs every device out.

**The badge stays on "Offline".** The hub isn't reachable from the phone right now. Taps are kept and sent later;
tap the badge to try straight away.

**The app won't open when I'm away.** Over plain `http://` a browser can't open the page without reaching the
hub. See [[the phone app|Phone-App]] for the ways around that (the Android app, Tailscale Serve, or the hub on the phone).

**Port 8420 is taken.** `edx-health serve --port 8421` (and use that port in addresses), or stop the other copy:
`edx-health services status`.

## Numbers

**Steps are too high.** Steps from different sources add up. If a phone and a watch both report the same walk,
send only one. Apple Health imports already pick one source per day.

**Yesterday's import shows nothing today.** Imports are history: they fill past days, and today's totals come
from live posts and what you log. Today is left out of imports because it isn't over.

**A medication shows as not taken, but I took it.** "Taken" is per day and resets at midnight. If two devices
ticked and unticked it close together, the later timestamp wins; check both clocks.

**The cycle day looks wrong.** It counts from the most recent day of Light, Medium or Heavy flow that came more
than 7 days after the previous one. Log missed days for earlier dates and it's recalculated.

**A device is missing from the Sync tab.** Its journal hasn't reached this computer's `~/RBIHealth/sync`.

## Imports

**A file stays in the inbox.** It isn't a kind that's read (`.xml`, `.csv`, `.json`, or a Gadgetbridge database
named `Gadgetbridge` or ending `.db`/`.sqlite`), or reading it failed. Run `edx-health import FILE` to see why.
Gadgetbridge databases need Python.

**An Apple Health export takes a long time.** Exports of several years are large; the import reads them a line
at a time and can take minutes.

## Starting over

Everything is in `~/RBIHealth`. Move or delete that folder to start fresh; back it up first if in doubt
(`edx-health backup`).

## Still stuck

[Open an issue](https://github.com/Edx-X11/EDX-HEALTH/issues) with what you ran and what it printed
(`edx-health version`, and `rbis doctor` for RBIScript problems). Leave out your token and your health data.
