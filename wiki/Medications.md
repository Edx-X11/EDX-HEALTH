# Medications and supplements

```sh
edx-health med add "Vitamin D3" "2000 IU" 09:00 30     # name, dose, time of day, doses you have
edx-health med take "Vitamin D3"                        # tick it for today (uses one dose)
edx-health med undo "Vitamin D3"                        # untick it (gives the dose back)
edx-health med refill "Vitamin D3" 60                   # add doses
edx-health med remove "Vitamin D3"
edx-health med list
```

The phone app and the desktop window do the same with buttons. Names aren't case-sensitive. Adding a medication
that already exists updates its dose, time and supply.

## How "taken" and supply work

- A medication is **taken today** when the most recent take or undo for it, on today's date, is a take. It
  resets by itself at midnight, because yesterday's take was for yesterday.
- **Supply** is what you entered, minus one for each take, plus one for each undo, plus refills. It never drops
  below zero.
- **Low supply** means 3 doses or fewer.

## Reminders

With the background services installed (`edx-health services install`), every half hour:

- a medication whose time (`09:00`) has passed and isn't ticked gets one reminder for the day;
- low supply is mentioned once a day.

Reminders are desktop notifications on Linux (through `notify-send`) and macOS. On Windows they are written to
the service's log (`%LOCALAPPDATA%\RBIScript\logs`); there is no pop-up there yet. On Android,
`tools/android_termux.sh` shows one notification a day while medications are still due. A schedule that isn't a time of day, such as "Daily" or "As needed", is never chased.

EDX-HEALTH records what you tell it. It doesn't know your prescription and can't tell you what or when to take.
