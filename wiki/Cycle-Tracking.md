# Cycle tracking

Log a day's flow as **None**, **Spotting**, **Light**, **Medium** or **Heavy**, with optional symptoms and
mood. One entry is kept per day: logging a day again replaces it. You can log earlier days from the phone app
(the *Day* field) or the command line (`edx-health cycle Medium Cramps Steady 2026-03-04`).

Everything below is worked out from the days you logged, so every device shows the same thing.

> These are calendar estimates for personal tracking. They aren't medical advice and must not be used as
> contraception or to plan a pregnancy. Bodies vary from cycle to cycle.

## Period starts

A day of Light, Medium or Heavy flow starts a new period when the previous such day was more than 7 days
earlier. Spotting doesn't start a period.

## Cycle length

The average gap between the starts of your last periods (up to six gaps). Gaps shorter than 15 days or longer
than 60 are left out of the average, since they usually mean a missed log. Until two periods are logged, the
"usual cycle length" from your goals is used (28 unless you change it: `edx-health goal cycle_len 30`).

## Cycle day and next period

Cycle day 1 is the first day of the most recent period. The next period is expected the day after the cycle
length runs out.

## Phase estimate

With a cycle of *L* days, ovulation is estimated at day *L − 14*:

| Phase | Days |
|---|---|
| Menstrual | 1 to 5 |
| Follicular | 6 up to 6 days before estimated ovulation |
| Ovulatory | from 5 days before estimated ovulation to 1 day after |
| Luteal | after that, to day *L* |
| Late | past day *L* |

For a 28-day cycle that's Menstrual 1–5, Follicular 6–8, Ovulatory 9–15, Luteal 16–28.

If nothing has been logged for more than 120 days, no cycle day is shown.
