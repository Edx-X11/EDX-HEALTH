# Widgets

Every widget reads the hub's small summary at `/api/widget` (see [[Hub API|Hub-API]]). They're in the `widgets`
folder of your install (`~/.local/share/edx-health/widgets`).

The Waybar module is run by this project's tests. The Rainmeter skin, the Scriptable widget and the KWGT
formulas are written to those apps' documented formats but haven't been through automated tests; if one
misbehaves, please [open an issue](https://github.com/Edx-X11/EDX-HEALTH/issues).

## Linux: Waybar

`widgets/linux/waybar_health.sh` prints Waybar's JSON: heart rate, steps and medications due in the bar, the
full day in the tooltip. When the hub isn't running it works the numbers out from the journals itself.

`~/.config/waybar/config`:

```json
"custom/edx-health": {
    "exec": "~/.local/share/edx-health/widgets/linux/waybar_health.sh",
    "return-type": "json",
    "interval": 60,
    "on-click": "edx-health"
}
```

`~/.config/waybar/style.css`:

```css
#custom-edx-health { color: #e7a3ad; }
#custom-edx-health.done { color: #8fd6a5; }
#custom-edx-health.due { color: #f0a359; }
```

Classes: `ok`, `done` (step goal reached), `due` (medications still to take), `offline` (no data).

## Windows: Rainmeter

Copy `widgets/windows/EdxHealth.ini` to `Documents\Rainmeter\Skins\EdxHealth\EdxHealth.ini` and load it from
[Rainmeter](https://www.rainmeter.net/)'s Manage window. It shows steps and water with bars, heart rate, active
energy, the cycle line and medications due, refreshing once a minute from the hub on the same computer.

## iPhone, iPad and Mac: Scriptable

1. Install [Scriptable](https://scriptable.app/), make a new script and paste in `widgets/apple/EdxHealthWidget.js`.
2. Set `HUB` at the top to the address from `edx-health url`.
3. Add a Scriptable widget to the home screen and choose the script.

It keeps the last answer, so it still shows numbers (marked *offline*) when the hub is out of reach.

## Android: KWGT and Termux:Widget

`widgets/android/kwgt_formulas.txt` has formulas for [KWGT](https://play.google.com/store/apps/details?id=org.kustom.widget)
for each number, and a progress bar for steps.

`widgets/android/termux-shortcuts/` has one-tap home-screen buttons for Termux:Widget: copy the scripts to
`~/.shortcuts`, set `HUB` and `TOKEN` in `edx-log.sh`, and add the Termux:Widget widget. `Water 250ml.sh` and
`Exercise 15min.sh` are examples; copy one to make your own.

## Make your own

```sh
curl -s http://localhost:8420/api/widget
edx-health widget            # the same, with no hub running
```
