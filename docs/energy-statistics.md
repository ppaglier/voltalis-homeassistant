# Energy statistics

Code: `apps/home_assistant/stats_publishers/energy_statistics.py` (`VoltalisEnergyStatisticsPublisher`).

## Why external statistics

Voltalis gives consumption **per hour, after the hour has ended**, and keeps months of history. A `total_increasing` sensor would count that energy at the moment Home Assistant reads it, and it could not import history. So the integration writes **external statistics** to the Recorder instead (`async_add_external_statistics`). Each row covers one hour and is stored at that hour's timestamp:

- `state` holds the energy of the hour;
- `sum` holds the running total.

The `*_energy_daily*` sensors still exist for dashboards. They have `state_class = None`, so the Energy dashboard does not use them.

## Published series

For each tariff of the contract: the base tariff alone, or base, `peak` and `off-peak` on a peak/off-peak contract.

| Series | Statistic ID | Unit |
|---|---|---|
| Whole home | `voltalis:{site_id}_system_energy_daily[_peak\|_off_peak]` | Wh |
| Whole-home cost | `voltalis:{site_id}_system_energy_cost[_peak\|_off_peak]` | EUR |
| Per device | `voltalis:{site_id}_{device_id}_device_energy_daily[_peak\|_off_peak]` | Wh |

- Cost is hourly energy × kWh price ÷ 1000. On a peak/off-peak contract, the total cost is peak cost + off-peak cost.
- The name shown is "<device name> <translated label>". Renaming a device in Home Assistant therefore renames its statistics at the next publication.
- **Statistic IDs are a public contract.** Changing them cuts users off from their history.

## When it publishes

- **Every hour.** The daily-energy coordinator refreshes at HH:05 and the publisher listens to it. Updates that arrive close together are merged into a single publication task. Publications never overlap, because a lock is shared with the backfill. For each series, the publisher reads the last stored row, then appends only newer hours and carries the `sum` forward.
- **Backfill.** It runs after a **new entry** or a **reconfigure**, but not on a restart. It works as follows:
  - the config flow sets a flag in `hass.data[DOMAIN]`, which setup reads;
  - it runs in the background and shows a persistent notification until it is done;
  - it fetches the full days from 365 days ago to yesterday;
  - it merges the API values with the rows already stored, then **recalculates the sums** (`__build_replacement_statistics`);
  - it is cancelled on unload.

  To force a backfill, users can run *Reconfigure* on the integration.

Nothing is published when the Recorder is not loaded or when there is no energy contract.

## Points of attention

- `add_statistic_listener` / `get_latest_value` compute today's value for each series, but no entity uses them yet.
- `ClearLongTermStatisticsTask` in `migrations/energy_migration.py` is never called.
- Translations are loaded again for every series on every publication.
- The backfill makes 365 API calls, one after the other.
