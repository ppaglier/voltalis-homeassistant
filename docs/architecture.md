# Architecture

The integration has two parts:

- **`lib/`**: a library that knows the Voltalis business rules and API. It can be tested without starting Home Assistant.
- **`apps/home_assistant/`** and the platform files: a thin layer that wires the library into Home Assistant.

```mermaid
flowchart LR
    ENT["Entities"] -- read --> COORD["Coordinators"]
    ENT -- actions --> APP
    COORD --> APP["lib/application<br/>handlers"]
    APP --> DOM["lib/domain<br/>models · rules · interfaces"]
    INFRA["lib/infrastructure<br/>HTTP client · API provider"] -. implements .-> DOM
    INFRA --> API[("Voltalis API")]
    COORD --> PUB["Statistics publisher"] --> REC[("Recorder")]
```

## Directory map

```
custom_components/voltalis/
├── __init__.py, config_flow.py, const.py
├── climate.py, sensor.py, select.py, switch.py, water_heater.py, button.py   # platforms: create entities
├── diagnostics.py             # file downloaded by the user to report an issue
├── apps/home_assistant/
│   ├── home_assistant_module.py   # builds everything, setup / unload
│   ├── running_actions.py         # actions that run until their end, even when cancelled
│   ├── services.py                # service actions, registered once by async_setup
│   ├── coordinators/              # polling, one per data type
│   ├── entities/                  # device, system and energy-contract entities
│   ├── load_shedding/             # stop of the load shedding and its cooldown
│   ├── stats_publishers/          # energy statistics (see energy-statistics.md)
│   └── migrations/                # renames legacy unique IDs on upgrade
└── lib/
    ├── voltalis_module.py         # creates every handler
    ├── domain/                    # models, enums, builders, exceptions, interfaces
    ├── application/               # one handler per use case (+ commands, queries, DTOs)
    └── infrastructure/            # aiohttp client, Voltalis API provider, API DTOs, stubs
```

`domain/` and `application/` are split by business area: `devices_management`, `energy_contracts`, `load_shedding` and `programs_management`. Tests sit next to the code they cover, in a `tests/` folder. Home Assistant end-to-end tests are in `custom_components/voltalis/tests/`.

## Where this architecture comes from

The code combines several known patterns. Each one is applied only as far as it helps an integration of this size.

| Pattern | What we take from it | What we leave out |
|---|---|---|
| [Domain-Driven Design](https://www.domainlanguage.com/ddd/) (Eric Evans) | Code split by business area, Voltalis vocabulary in the names, rules in the domain, domain services such as `ClimateManagementService` | Aggregates, repositories, domain events |
| [Hexagonal architecture](https://alistair.cockburn.us/hexagonal-architecture/), or ports and adapters (Alistair Cockburn) | The domain declares interfaces (ports), the outside implements them (adapters) | Interfaces on the calling side: Home Assistant calls the handlers directly |
| [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html) (Robert C. Martin) | Dependencies point inwards, one class per use case | Separate input and output models at every boundary |
| [CQRS](https://martinfowler.com/bliki/CQRS.html) (Greg Young) | Reads and writes are separate handlers, with `Query` and `Command` objects | Separate read and write models, message bus, event sourcing |

**Domain-Driven Design** gives the three layers (`domain`, `application`, `infrastructure`) and the business areas:
`devices_management`, `energy_contracts`, `load_shedding` and `programs_management`. The vocabulary is described in
[voltalis-api.md](voltalis-api.md).

**Hexagonal architecture** explains who implements what:

| Role | In this repository |
|---|---|
| Ports | `VoltalisProvider`, `HttpClient`, `DateProvider`, in `lib/domain/shared/providers/` |
| Adapters called by the library | `VoltalisProviderVoltalisApi`, `HttpClientAiohttp` (extended by `VoltalisClientAiohttp`), `DateProviderReal`, in `lib/infrastructure/` |
| Adapters used by the tests | `VoltalisProviderStub`, `VoltalisClientStub`, `DateProviderStub` |
| Adapter that calls the library | `apps/home_assistant/` and the platform files |

**The dependency rule** comes from Clean Architecture:

- `domain/` imports neither `application/` nor `infrastructure/`;
- `application/` imports `domain/`, never `infrastructure/`;
- nothing in `lib/` imports Home Assistant. Only this last rule is checked by the linter (`TID251`): the first two
  rely on code review.

**CQRS** is used in a light form. A handler either reads (`Get…Handler`) or writes (`Set…Handler`, `TurnOff…Handler`,
`DisableManualModeHandler`), never both. Most handlers that need input receive a `Query` or a `Command`;
`SetProgramHandler`, `GetDevicesDailyEnergyHandler` and `StopModulationHandler` take plain parameters instead. Both sides share the same models
and the same `VoltalisProvider`.

Three other choices complete the picture:

- **Dependency injection by hand.** Constructors receive the ports they need, without a framework.
  `VoltalisHomeAssistantModule` creates the adapters and `VoltalisModule` creates the handlers.
- **Builders and stubs for the tests**, so a test only states the values it cares about.
- **Coordinators and entities** follow the
  [Home Assistant conventions](https://developers.home-assistant.io/docs/integration_fetching_data/), not the patterns
  above. They stay thin and delegate to the handlers. They do read domain models and enums directly: another set of
  models would add code without protecting anything.

## The library (`lib/`)

**Domain.** The domain holds the Pydantic models (`Device`, `ManualSetting`, `EnergyContract`, `EnergyRecord`, `Program`…), the enums and the exceptions (`VoltalisAuthenticationException`, `VoltalisConnectionException`, `VoltalisValidationException`). It also defines three interfaces:

- `VoltalisProvider`: all Voltalis data access;
- `HttpClient`;
- `DateProvider`: without a time zone, `get_now()` returns the naive local time that Voltalis uses. `DateProviderReal`
  reads Home Assistant's time zone at every call, because the one of the system can differ (a container is often in
  UTC). Add a duration in UTC and convert the result with `to_local()`, so that it stays right when the clocks change.

Every model has a builder that tests use to create data, for example `DeviceBuilder().with_id(1).build()`. Only the small `LivePower` and `EnergyRecord` have none.

**Application.** One handler per use case, with a `handle(...)` method. Handlers come in three kinds:

- *fetchers* called by coordinators, such as `GetDevicesHandler`;
- *derivers* that turn cached data into Home Assistant concepts with no I/O, such as `GetClimateModeHandler` or `GetDevicePresetHandler`;
- *actions* called by entities, such as `SetDevicePresetHandler`.

Every device action ends up as an update of the device's Voltalis *manual setting* (`ClimateManagementService`). Programs are switched on and off with `toggle_program`. `VoltalisModule.setup_handlers()` creates all the handlers.

**Infrastructure.**

- `VoltalisClientAiohttp` handles the HTTP side:
  - login on the site of the config entry; with no `site_id` (entries created before multi-site support), reads the default site from `/api/account/me`;
  - `get_sites()` lists the account sites for the config flow;
  - adds the Bearer token to every request and fills in the `{site_id}` route placeholder;
  - on a 401, logs in again and retries **once**. Requests refused at the same time share one login, and its failure. Refused credentials are not sent again for `REFUSED_LOGIN_DELAY` (15 minutes), so that a wrong password does not lock the account;
  - gives up after `REQUEST_TIMEOUT` (60 seconds). An answer that is not valid JSON, or a login without token, is an `HttpClientException` like the network errors.
- `VoltalisProviderVoltalisApi` implements `VoltalisProvider`:
  - checks every payload against a DTO in `dtos/voltalis_api/`. In a list, an invalid item is left out with a warning, so that a value added by Voltalis does not make the other devices unavailable. The whole answer is refused if no item is valid, or if the invalid one is a contract or an enabled program: without it, the site would look like a site that has none. A device left out during the setup gets its entities once its data are valid. Error messages never contain the values, which are personal data;
  - converts the DTOs into domain models;
  - turns HTTP and validation errors into `Voltalis*Exception`.
- Endpoints are listed in [voltalis-api.md](voltalis-api.md).

**Conversion tables.** `lib/` never imports Home Assistant: the ruff rule `TID251` (`pyproject.toml`) forbids any `homeassistant` or `custom_components.voltalis.const` import there. The library has its own enums (`ClimateModeEnum`, `ClimateActionEnum`, `DeviceCurrentPresetEnum`, `DeviceCurrentModeEnum`, `WaterHeaterCurrentOperationEnum`). `apps/home_assistant/converters.py` holds one table per enum, library → Home Assistant (`*_TO_HA`), and its reverse (`*_FROM_HA`), built automatically and checked to be one-to-one. Entities convert every value they read or write with these tables, even when both sides use the same string, so a change in Home Assistant or in the library only touches the tables. The Home Assistant values are entity states seen by users (automations, translations): `test_converters.py` pins them. The Voltalis API ↔ library direction lives in the DTOs of `lib/infrastructure/`.

## The Home Assistant layer

### Setup and unload

`VoltalisHomeAssistantModule.async_setup_entry` runs these steps in order:

1. log in on the entry's site (`entry.data["site_id"]`, or the account default site for older entries), then read the account sites (`check_site`). A connection error raises `ConfigEntryNotReady` (Home Assistant retries later); invalid credentials raise `ConfigEntryAuthFailed` (Home Assistant starts the reauth flow). A stored site that is no longer on the account raises `ConfigEntryError` (retrying cannot help) and creates a repair issue, deleted by the next successful setup or with the entry; an invalid `/api/account/me` answer raises `ConfigEntryNotReady`;
2. store the module, the `site_id` and whether the account has several sites in `entry.runtime_data`. With several sites, the system device is named `Voltalis ({site_id})` and its entity IDs start with `voltalis_{site_id}_`, so the sites do not get the same names. An entry created before multi-site support has no `site_id`: the default site is stored in `entry.data` and its unique ID becomes `{username}_{site_id}`, like the entries added since (kept as is if another entry already uses it). Its title becomes `{username} ({site_id})` if it was still the default one (the username);
3. create the coordinators and run their first refresh in parallel;
4. migrate legacy unique IDs;
5. set up the platforms;
6. remove devices that have no entities left;
7. reload the entry later if the contract sensors have to be created: first contract, other type, or device deleted by the user;
8. start the statistics publisher. It catches up in the background, importing a year of history when no statistic exists yet.

If a step fails, the module stops what it started and logs out: Home Assistant does not unload an entry whose setup failed.

Unload runs in reverse: stop the publisher (cancelling a running update), wait for the running actions (the next setup reads the away mode and the date of the next stop that they store), unload the platforms, stop the coordinators, log out. Home Assistant does not unload the entries when it stops: a shutdown job waits for these actions too. A failed logout does not prevent the unload, and a logged out client never logs in again by itself. A change in the options reloads the entry (`OptionsFlowWithReload`), and so do the reconfigure and reauth steps (`async_update_reload_and_abort`): the integration has no update listener.

Each entry has its own logger, `custom_components.voltalis.{entry_id}`, at the level of its `log_level` option (set in
`VoltalisHomeAssistantModule`). It is injected in the HTTP client, the provider, the handlers and the coordinators: do
not log with `getLogger(__name__)`, whose level would be shared by every entry. The integration never sets the level of
`custom_components.voltalis`: when it has one, it was set in Home Assistant and replaces the option of every entry.

### Coordinators

They all extend `BaseVoltalisCoordinator`. Each one calls a single handler and returns a `dict[id, …]`.

| Coordinator | Refresh |
|---|---|
| devices, device health, programs | every minute |
| energy contract | every day |
| live power | at HH:00, :10, :20, :30, :40, :50 |
| daily energy | at HH:05, once the previous hour is complete |

The last two follow the clock (`async_track_time_change`) rather than an interval. New hourly data is then fetched as soon as it exists. Always pass `second=0`: without it, Home Assistant calls the coordinator at every second of the matching minutes. The live power is requested once more 30 seconds after the connection is lost (network error, timeout or HTTP error), instead of staying unavailable until the next slot. The energy contract and the daily energy are requested again every 5 minutes until they succeed, whatever requested the failed refresh, because their next update is far away. None of them is requested when polling is disabled in the system options of the entry.

`BaseVoltalisCoordinator` turns any error into `UpdateFailed`, which makes the entities unavailable. An authentication error also starts the re-authentication flow (only one, whatever the number of coordinators): this is the case when an expired session cannot be renewed with the stored credentials, also when the outage started with another error. A login refused once the unload has started is ignored: its credentials are no longer in use, and the flow would reload the entry. An entity that overrides `_handle_coordinator_update` must always end with the parent method: it writes the state, also when only the availability changed. Home Assistant logs the first error of an outage and its end, so the coordinator does not log them again (quality scale rule `log-when-unavailable`). It only adds, once per outage, an error of another kind that appears later, and the stack trace of an unexpected one. A connection error raises `UpdateFailedUnreachable`, logged at info level; the others are logged at error level. During the setup, the error is the reason of the `ConfigEntryNotReady`, which Home Assistant logs once; the stack trace of an unexpected error is logged at each attempt, as each one has new coordinators. The program coordinator also warns once when several programs are enabled, until they change.

### Entities

`VoltalisBaseEntity` has three subclasses:

- `VoltalisDeviceEntity`: one Home Assistant device per appliance;
- `VoltalisSystemEntity`: a single "Voltalis" device;
- `VoltalisEnergyContractEntity`.

An entity's translation key also serves as the end of its unique ID: `{site_id}_[{device_id}_]{translation_key}`. Home Assistant builds the entity ID from the translated name, in its own language: never set `self.entity_id`, which would be the same in every language. When the entity ID must not follow the name, as for the daily energy, set `_object_id_translation_key`.

Entities read from their coordinator and write through a handler. Every action runs inside `VoltalisBaseEntity._async_voltalis_action`: it turns the library exceptions into a translated `HomeAssistantError`, then refreshes the coordinator at once, also after a failure: the next action is built from its data. `async_request_refresh` is not enough, as it can wait 10 seconds. An action whose result must be kept even when its caller is cancelled (an automation that restarts) runs in `RunningActions.async_run`, like the refresh itself: a cancelled refresh makes every entity of the coordinator unavailable. The unload waits for these actions before it removes the entities. Voltalis does not know the away mode of a water heater: the entity restores it with `RestoreEntity`. The energy contract entities follow the current contract of the site, whose id changes when it is replaced. The first state comes from the data that the coordinator already has when the entity is added (`VoltalisBaseEntity.async_added_to_hass`): do not use `update_before_add`, which would request the same data again for each entity. `services.py` registers the `set_manual_mode`, `disable_manual_mode` and `set_quick_boost` actions in `async_setup`, not with the climate platform: Home Assistant can then check the automations that use them when no entry is loaded.

**Errors shown to the user** are translated: raise a Home Assistant exception with a `translation_key` of the `exceptions` section of `strings.json`, never with a text only. **Icons** are in `icons.json`, by translation key and state, never in the entities.

**Devices added and removed.** The platforms create the entities of the devices with `async_add_device_entities`, which listens to the coordinator and adds those of a new device. A device that is no longer in the data of the coordinator keeps its entities, unavailable. It is not deleted automatically: it can also be missing because its data are invalid, and the user would lose its settings. `async_remove_config_entry_device` lets the user delete it, and only it.

### Diagnostics

`diagnostics.py` returns the options of the entry, and the last data and error of each coordinator. Users share this file publicly: `TO_REDACT` hides the personal fields. Add any new personal field of a domain model to it. The message of an error is only kept for the exceptions of the library, which never hold the values of Voltalis.

### Load shedding stop

`StopModulationHandler` applies the rules of `lib/domain/load_shedding/stop_modulation_rules.py`: one stop every 12 hours,
or 5 minutes after a failure. `StopModulationManager` keeps the date of the next allowed stop, shared by the button and
the timestamp sensor. It writes it at once in Home Assistant's storage (`voltalis.{site_id}.stop_modulation`), so that a
restart, a reload or adding the entry again does not give an extra stop. The button is unavailable until that date, and a
timer enables it again.

**Temporary, for issue 97:** `VoltalisProviderVoltalisApi.capture_load_shedding` logs the raw answers of
`LOAD_SHEDDING_CAPTURE_ROUTES` at debug level, one request at a time. It has its own button, which only exists when the
`log_level` option of the entry is `debug`, and it never stops the load shedding. Remove the capture and its button once
the field that tells that a load shedding is in progress is known.

### Migrations on upgrade

Old versions used IDs without the site prefix and different suffixes (`device_daily_consumption`, `live_consumption`…). `migrations/energy_migration.py` runs at **every** setup, before the platforms are set up, so it must stay idempotent. It does two things:

- adds `{site_id}_` to device identifiers;
- renames entity unique IDs through `CUSTOM_SUFFIX_MAPPING`, trying the longest suffix first. For a base contract, `BASE_CONTRACT_SUFFIX_MAPPING` takes precedence: its old "current price" sensor becomes the single kWh price sensor;
- keeps the statistics of the old energy sensors. They lost their state class, so Home Assistant raises a repair issue that lets the user keep or delete them.

Entity IDs and user customisations are kept.

**Renaming a translation key changes the unique ID.** Add the old and new keys to `CUSTOM_SUFFIX_MAPPING` and keep the existing entries.

## Why it is built this way

- **Separate library.** The Voltalis rules are the complicated part: mapping modes and programming to Home Assistant presets, building manual settings, peak and off-peak tariffs. In the library they get fast unit tests, and the undocumented API stays behind a single interface.
- **One coordinator per data type.** Data refreshes at the rate it actually changes, and a failing endpoint only affects its own entities once the entry is set up. During the setup, all of them must answer.
- **External statistics for energy.** Voltalis reports consumption per hour, after the fact. See [energy-statistics.md](energy-statistics.md).
- **IDs prefixed with the site.** Two accounts or sites can no longer collide.
