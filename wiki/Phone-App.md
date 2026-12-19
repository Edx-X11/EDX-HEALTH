# The phone app

The hub serves a small web app, in E_DX Rose (Rose Dawn when your phone is in light mode). It works in any
modern browser on Android and iOS, and can be added to the home screen.

## Open it

On the computer:

```sh
edx-health serve
edx-health url
```

`edx-health url` prints an address like `http://192.168.1.20:8420/?token=…`. Open it on your phone. The token is
kept in a cookie after the first visit, so the address bar shows just the hub's address afterwards.

- **Android (Chrome)**: menu → *Add to Home screen*.
- **iPhone (Safari)**: Share → *Add to Home Screen*.

## What you can do

Everything the desktop does, with forms for exact values: log activity, food and drink, any vital reading; log
cycle days with symptoms and mood (for today or an earlier day); add medications, tick them off, refill and
remove them; edit your Medical ID and daily goals; and download a report for EDX Quill.

Under *Goals, export and devices → This device* you can name the phone. That name is recorded on everything it
logs.

## When the hub can't be reached

Every tap is saved in the phone's browser first, with its own id, and sent to the hub when it answers. The badge
at the top shows where things stand:

| Badge | Meaning |
|---|---|
| **Synced** | Everything has been saved by the hub |
| **Syncing 3** | Three taps are on their way |
| **Offline · 3 queued** | The hub can't be reached; three taps are waiting on this phone |

Queued taps are sent automatically when the hub is back (and when you tap the badge). Because each tap carries
its own id, sending the same queue twice never counts anything twice.

### Opening the app with no connection at all

Browsers only let a page install itself for offline use (a service worker) over **HTTPS** or on `localhost`.
That means:

| How you reach the hub | Taps queue while the page is open | The app opens with the hub unreachable |
|---|---|---|
| `http://192.168.x.x:8420` on your Wi-Fi | Yes | No: the browser needs the hub to load the page |
| `https://…ts.net` through Tailscale Serve | Yes | Yes |
| `http://localhost:8420` (the hub running on the phone in Termux) | Yes | Yes |

**Tailscale Serve** gives the hub an HTTPS address on your own Tailscale network. On the computer running the hub:

```sh
tailscale serve --bg 8420
```

Then open `https://<computer>.<your-tailnet>.ts.net/?token=…` on the phone (the token is the one in
`edx-health url`). This also works away from home, since Tailscale connects your devices wherever they are.

**The Android app.** [[The Android app|Android-App]] opens with no connection whatever the hub's address is, and
its Full edition doesn't need a hub at all.

**The hub on the phone itself**: in Termux, `pkg install python`, install EDX-HEALTH, run `edx-health serve` and
open `http://localhost:8420`. The phone then keeps its own journal, which [[syncs|Sync-Between-Devices]] with your
other devices.

## The token

Requests from the computer running the hub need no token. Every other device must send it; the phone app does
that with its cookie. If the phone says it needs the token, open the address from `edx-health url` again.
`edx-health serve --new-token` makes a new token, which signs every other device out. More on
[[Privacy and security|Privacy-and-Security]].
