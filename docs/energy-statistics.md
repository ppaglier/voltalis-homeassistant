# Energy statistics

Code: `apps/home_assistant/stats_publishers/energy_statistics.py` (`VoltalisEnergyStatisticsPublisher`).

## Why external statistics

Voltalis gives consumption **per hour, after the hour has ended**, and keeps months of history. A `total_increasing` sensor would count that energy at the moment Home Assistant reads it, and it could not import history. So the integration writes **external statistics** to the Recorder instead (`async_add_external_statistics`). Each row covers one hour and is stored at that hour's timestamp:

- `state` holds the energy of the hour;
- `sum` holds the running total.

The `*_energy_daily*` sensors still exist for dashboards. They have `state_class = None`, so the Energy dashboard does not use them. They show today's completed hours only, so they lag by about one hour: their names say so ("Energy today (1 h delay)").

## Published series

For each tariff of the contract: the base tariff alone, or base, `peak` and `off-peak` on a peak/off-peak contract.

| Series | Statistic ID | Unit |
|---|---|---|
| All the devices | `voltalis:{site_id}_system_energy_daily[_peak\|_off_peak]` | Wh |
| Cost of all the devices | `voltalis:{site_id}_system_energy_cost[_peak\|_off_peak]` | EUR |
| Per device | `voltalis:{site_id}_{device_id}_device_energy_daily[_peak\|_off_peak]` | Wh |

- Cost is hourly energy × kWh price ÷ 1000. On a peak/off-peak contract, the total cost is peak cost + off-peak cost.
- The name shown is "<device name> <translated label>". Renaming a device in Home Assistant therefore renames its statistics at the next publication. Energy series use the `statistic_energy*` labels, not the entity names, which mention the delay.
- **Statistic IDs are a public contract.** Changing them cuts users off from their history.

## How it publishes

The publisher follows Home Assistant's `suez_water` integration. Each update:

1. reads the last row stored for every expected series (`get_last_statistics`);
2. fetches from the API every day from the oldest of those rows' days to yesterday. If a series has no row yet (first setup, new device, new tariff), it starts `HISTORY_DAYS` (365) days ago. Like the coordinator, it keeps only the hours that ended more than `PUBLISH_DELAY` (1 hour) ago: at 00:05, yesterday's 23:00 waits for the next update;
3. adds **today's completed hours** from the daily-energy coordinator, with no extra API call;
4. for each series, keeps only the hours **after** that series' last row and continues its `sum`.

Consequences:

- **Hours missed while Home Assistant was stopped are caught up** at the next update, whatever the gap.
- **Values Voltalis corrects after they were published are ignored**, as in `suez_water`. Nothing is ever rewritten.
- Past days are written in batches of `DAYS_PER_BATCH` (30) days, so an interrupted import resumes where it stopped.
- Each update waits for the Recorder to write its rows, so the next update reads them back.

## When it publishes

- **At setup**, in a background task, so the setup never waits for it. When a series has no statistic yet, the update imports a year of history (365 API calls, one after the other) and shows a persistent notification until it ends. There is no flag to set: a new site ID, a new device, or statistics deleted by the user, start a new import. A series that still has no row after an import (no data at Voltalis) does not start another one until the next restart. An import that fails runs again at the next update.
- **Every hour**, after the daily-energy coordinator refreshes at HH:05. If an update is still running (for example the history import), the refresh is skipped: the next update appends what it missed.
- **After each refresh of the energy contract**, in the same way. Listening to it also keeps the contract up to date when all its sensors are disabled.
- A failed update is logged (at info level when Voltalis cannot be reached) and does not stop the next ones. Unload cancels a running update.

Nothing is published when the Recorder is not loaded or when there is no energy contract.

## Points of attention

- Costs use the contract's **current** prices, for history too.
- A new series gets the year of history, but existing series only take hours after their last row. A device's history therefore does not reach the whole-home series retroactively.
- A series that already has rows never gets older hours: history missing before its first row stays missing, unless its statistics are deleted.
