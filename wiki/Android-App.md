# The Android app

EDX-HEALTH has an Android app in two editions. Both are the same phone app you get in a browser, packed into an
APK so it opens with no connection and sits on your home screen like any other app.

| | **Full** | **Lite** |
|---|---|---|
| File | `edx-health-full-<version>.apk` | `edx-health-lite-<version>.apk` |
| What it is | Keeps its own journal on the phone | A companion to the hub on your computer |
| Needs a hub | No. A hub is optional. | Yes, to save and show your data |
| With no connection | Everything works | Opens and takes taps, which wait until the hub is reachable |
| Syncs by | A sync folder (Syncthing-Fork and the like), and/or trading events with a hub | Sending taps to the hub |
| App id | `xyz.etworks.edxhealth` | `xyz.etworks.edxhealth.lite` |

They have different ids, so both can be installed at once. If you're not sure which you want: **Full**.

## Install

1. On the phone, open the [latest release](https://github.com/Edx-X11/EDX-HEALTH/releases/latest) and download the
   APK you want.
2. Open the downloaded file. Android asks whether to allow your browser to install apps: allow it, then install.

The app isn't on Google Play. Android 7.0 or newer.

### Updates

There's no automatic update: download the newer APK and open it. Whether it installs **over** the old one depends
on how the release was signed, which each release's notes say:

- *Signed with your own key*: it updates in place and keeps everything.
- *Signed with a throwaway key*: Android refuses to update. Uninstall the old app, then install the new one.
  **Uninstalling the Full edition deletes journals kept in the app's own storage**, so choose a sync folder first
  (below): journals in a folder you chose are not deleted.

Whoever maintains the repository can turn on signing with their own key: see [Signing](#signing).

## Full edition

It starts working straight away, saving to the phone. The badge at the top says where things stand:

| Badge | Meaning |
|---|---|
| **Saved on this phone** | Everything is in this phone's journal |
| **Saved · hub synced** | …and this phone and your hub have traded everything |
| **Saved · hub out of reach** | …and the hub couldn't be reached just now; it'll be tried again |

### Where the journals are

At first, in the app's own storage (`Android/data/xyz.etworks.edxhealth/files/sync`).

To sync with your other devices, open *Goals, export and devices → This app and your hub → Choose a sync
folder*, and pick (or make) a folder, for example `Documents/RBIHealth/sync`. What was saved so far is copied
there. Then share that folder with the `RBIHealth/sync` folders on your other devices using a file-sync app such
as Syncthing-Fork. The phone writes only its own file (`journal_<phone>.jsonl`) and reads everyone's, so
[[nothing can conflict|Sync-Between-Devices]].

### With a hub (optional)

Paste the address from `edx-health url` into *Hub address* and save. From then on the app and the hub trade
events: the hub gets everything the phone has, and the phone gets everything the hub has (kept in
`journal_hub_copy_on_<phone>.jsonl`). It happens when the app opens, every five minutes while it's open, and
when you tap the badge. Events are never counted twice, whichever way they travel.

## Lite edition

Open *Goals, export and devices → This app and your hub*, paste the address from `edx-health url`, and save.
It then behaves like [[the phone app|Phone-App]] in a browser, with one improvement: it opens with no connection
even when your hub is on plain `http://`. Taps made while the hub is out of reach wait on the phone.

## What the app doesn't do

- It doesn't read the phone's step sensor or show reminders. For steps, use
  [[the Termux script|Watches-and-Imports]]; reminders come from the desktop services.
- It doesn't make EDX Quill reports: those come from the hub or the desktop app.
- It can't import watch exports: put those in a computer's inbox.

## Permissions and privacy

The app asks for one permission, network access, and uses it only to reach the hub address **you** enter. It
contains no analytics and no third-party code. The Full edition can read and write only its own storage and a
folder you pick. Because your hub speaks plain `http://` on your own network, the app allows unencrypted
connections; see [[Privacy and security|Privacy-and-Security]].

## Signing

For releases whose APKs update in place, give the repository a signing key once. On any computer with Java:

```sh
keytool -genkeypair -v -keystore edx-health.jks -alias edx-health -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 edx-health.jks > edx-health.jks.txt        # macOS: base64 -i edx-health.jks -o edx-health.jks.txt
```

Then in the repository on GitHub: **Settings → Secrets and variables → Actions → New repository secret**, four
times:

| Secret | Value |
|---|---|
| `EDX_ANDROID_KEYSTORE_BASE64` | The contents of `edx-health.jks.txt` |
| `EDX_ANDROID_KEYSTORE_PASSWORD` | The keystore password you chose |
| `EDX_ANDROID_KEY_ALIAS` | `edx-health` |
| `EDX_ANDROID_KEY_PASSWORD` | The key password (the same as the keystore's unless you set another) |

Keep `edx-health.jks` and its password somewhere safe and private: an app can only ever be updated by the key
that first signed it. Don't commit it.
