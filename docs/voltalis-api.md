# Voltalis API

The Voltalis API is **not publicly documented**. This page records what the integration uses, based on `lib/infrastructure/providers/`.

Base URL: `https://api.myvoltalis.com`. Auth: `Bearer` token.

## Vocabulary

| Term | Meaning |
|---|---|
| Site (`site_id`) | A Voltalis home. An account can manage several sites (`defaultSite` + `otherSites`): each one is its own config entry, stored in `entry.data["site_id"]`. Entries created before multi-site support have no `site_id`: their first setup stores the account's default site in them. Every unique ID and statistic ID starts with it, so a site can only be added once. |
| Appliance (`Device`) | A heater, a water heater, or `OTHER`. `OTHER` appliances are ignored. One appliance = one Home Assistant device. |
| Manual setting | Voltalis' override of an appliance's schedule: mode, temperature, on/off, end date. It has **its own ID**, different from the appliance ID. Every device action updates a manual setting. |
| Mode | `comfort`, `eco`, `away` (frost protection), `temperature`, `on`. |
| Preset | What Home Assistant shows: the modes, plus `auto` (back to the schedule) and `off`. |
| Program | A site-wide schedule: user programs and quick settings (long leave, short leave, boost). |
| Energy record | One hour of consumption in Wh: `total`, plus `peak` / `off_peak` on peak/off-peak contracts. |

## Endpoints

| Method | Route | Used for |
|---|---|---|
| `POST` | `/auth/login` | Get the token. Not retried. |
| `GET` | `/api/account/me` | Account sites (`defaultSite`, `otherSites`) |
| `DELETE` | `/auth/logout` | Unload |
| `GET` | `/api/site/{site_id}/managed-appliance` | Devices |
| `GET` | `/api/site/{site_id}/manualsetting` | Manual settings |
| `PUT` | `/api/site/{site_id}/manualsetting/{id}` | Every device action |
| `GET` | `/api/site/{site_id}/autodiag` | Device health |
| `GET` | `/api/site/{site_id}/consumption/realtime` | Live power |
| `GET` | `/api/site/{site_id}/consumption/day/{YYYY-MM-DD}/full-data` | Hourly consumption per device |
| `GET` | `/api/site/{site_id}/subscriber-contract` | Energy contract |
| `GET` | `/api/site/{site_id}/quicksettings` | Quick settings |
| `GET` | `/api/site/{site_id}/programming/program` | User programs |
| `PUT` | `/api/site/{site_id}/quicksettings/{id}/enable` | Enable or disable a quick setting |
| `PUT` | `/api/site/{site_id}/programming/program/{id}` | Enable or disable a user program |
| `POST` | `/api/site/{site_id}/consumption/stopmodulation` | Stop the load shedding (no body) |

### Load shedding

Voltalis calls it "modulation" or "effacement". According to the
[user manual](https://www.voltalis.com/notice-voltalis), the home is not modulated for 6 hours after a stop. This was
not checked during a real load shedding.

No known field tells that a load shedding is in progress: MyVoltalis always shows its stop button. Candidates, with the
values seen on one site **without** load shedding (all its appliances were off), to compare with the captures of issue 97:

| Route | Field | Value |
|---|---|---|
| `consumption/welcome` | `systemStatus` | `true` |
| `consumption/welcome` | `messageTitle`, `messageText` | `welcome.message.title`, `welcome.message.content` |
| `managed-appliance` | `heatingLevel` | `2` on every appliance |
| `consumption/realtime?mode=TEN_SECONDS` | `totalConsumptionInWh` | `0`. MyVoltalis first sends `POST consumption/realtime`; whether it is required is unknown |
| `autodiag` | `status`, `consumptionStatus` | `OK` |

When an endpoint changes, update all of these together:

- the DTO in `dtos/voltalis_api/`;
- the provider;
- `VoltalisProviderStub`;
- the `MockVoltalisServer` route;
- the integration tests.
