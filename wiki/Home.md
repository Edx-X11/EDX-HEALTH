# EDX-HEALTH

Activity, vitals, cycle and medication tracking that stays on your own devices. No account, no cloud: your data is
a folder of plain text files (`~/RBIHealth`) that you can read, back up and sync however you like.

EDX-HEALTH has three parts that share that folder:

| Part | What it is | Needs |
|---|---|---|
| **Desktop app and commands** | A window in E_DX Rose and the `edx-health` command, written in [RBIScript](https://script.etworks.xyz/) | Java 21 and RBIScript |
| **Hub** | The phone app and the addresses watches post to, on port 8420 | Python 3 |
| **Tools and widgets** | Bluetooth heart rate, Gadgetbridge import, Android step counter, desktop and phone widgets | Varies; each page says |

## Start here

- [[Getting Started|Getting-Started]]: install it and log your first day
- [[The phone app|Phone-App]]: use it from your phone, including away from home
- [[The Android app|Android-App]]: an APK in two editions, Full (works by itself) and Lite (a companion to the hub)
- [[Watches and imports|Watches-and-Imports]]: Apple Watch, Garmin, Mi Band, chest straps, Apple Health exports
- [[Sync between devices|Sync-Between-Devices]]: how journals merge without conflicts

## What it tracks

- **Activity**: steps, active energy, exercise minutes, stand hours, against goals you set
- **Food and drink**: water, caffeine, protein, food energy
- **Vitals**: heart rate (with a recent-readings chart), blood oxygen, blood pressure, weight, sleep, temperature, mood, HRV
- **Cycle**: flow, symptoms and mood by day; cycle day, average length and a phase estimate ([[how it's worked out|Cycle-Tracking]])
- **Medications and supplements**: doses, times, a daily "taken" tick, supply left, low-supply warnings and reminders
- **Medical ID**: name, blood type, allergies, conditions, emergency contact

## Reference

- [[Command line|Command-Line]] · [[Medications]] · [[Widgets]] · [[EDX Quill export and backups|EDX-Quill-Export]]
- [[Hub API|Hub-API]] · [[Journal format|Journal-Format]] · [[Privacy and security|Privacy-and-Security]]
- [[Troubleshooting]] · [[Building and contributing|Building-and-Contributing]]

EDX-HEALTH is a personal tracker. It isn't a medical device and doesn't give medical advice.
