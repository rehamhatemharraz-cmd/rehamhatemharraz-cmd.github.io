# Day Plan

A small iPhone web app for the daily routine: work, CFA study, training and sleep.

- App: https://rehamhatemharraz-cmd.github.io/day/
- Calendar alerts (30 min before each key block): webcal://rehamhatemharraz-cmd.github.io/day/reminders.ics

## How times are set

- Wake = earliest sunrise of the month (Cairo) minus 25 min, rounded down to 5 min.
- Lights out = wake minus 9 hours.
- Months are split where Egypt's daylight saving time starts or ends.
- When lights out gets too early for an evening session, gym moves to the morning on Sun, Mon and Wed.

The app works these out in day/plan.js. scripts/build.py applies the same rules to write
day/reminders.ics, and the GitHub Action in .github/workflows reruns it on the 1st of every month.
