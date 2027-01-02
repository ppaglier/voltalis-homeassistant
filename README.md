
# Voltalis Home Assistant Integration

[![Stable][release-badge]][release-link]
[![Integration quality][integration-quality-badge]][integration-quality-link]
[![Active instalations][integration-active-instalations-badge]][integration-active-instalations-link]
[![All downloads][integration-all-downloads-badge]][integration-all-downloads-link]
[![Latest downloads][integration-latest-downloads-badge]][integration-latest-downloads-link]

**Languages** : [English](README.md) | [Français](README.fr.md)




<!-- Latest release -->
[release-badge]: https://img.shields.io/github/v/release/ppaglier/voltalis-homeassistant?label=release&sort=semver&logo=github
[release-link]: https://github.com/ppaglier/voltalis-homeassistant/releases/latest
<!-- Integration quality -->
[integration-quality-badge]: https://img.shields.io/badge/quality-platinum-e5e4e2
[integration-quality-link]: https://developers.home-assistant.io/docs/core/integration-quality-scale/#-platinum
<!-- Integration active instalations -->
[integration-active-instalations-badge]: https://img.shields.io/badge/dynamic/json?url=https://analytics.home-assistant.io/custom_integrations.json&query=%24.voltalis.total&color=brightgreen&label=active%20instalations&logo=homeassistant
[integration-active-instalations-link]: https://analytics.home-assistant.io/custom_integrations.json
<!-- Integration all downloads -->
[integration-all-downloads-badge]: https://img.shields.io/github/downloads/ppaglier/voltalis-homeassistant/total?&color=blue&logo=github
[integration-all-downloads-link]: https://github.com/ppaglier/voltalis-homeassistant/releases
<!-- Integration latest downloads -->
[integration-latest-downloads-badge]: https://img.shields.io/github/downloads/ppaglier/voltalis-homeassistant/latest/total?&color=blue&logo=homeassistantcommunitystore
[integration-latest-downloads-link]: https://github.com/ppaglier/voltalis-homeassistant/releases/latest
<!-- Marketplace button -->
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=ppaglier&repository=voltalis-homeassistant&category=integration
<!-- HACS button -->
[hacs-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[hacs-link]: https://my.home-assistant.io/redirect/hacs_repository/?owner=ppaglier&repository=voltalis-homeassistant&category=integration



## About Voltalis

Voltalis is a French company that provides smart energy management solutions to help households and businesses reduce electricity consumption and support grid stability. Their innovative technology helps optimize energy usage while maintaining comfort, allowing users to:

- Monitor real-time energy consumption of their heating and water heating devices
- Reduce electricity bills through smart energy management
- Contribute to grid stability and environmental sustainability
- Gain insights into their energy usage patterns

You can learn more about their solutions on their official website: [https://www.voltalis.com](https://www.voltalis.com).

This integration allows you to connect your Voltalis devices to Home Assistant, enabling you to monitor your energy consumption and device connectivity status directly from your Home Assistant dashboard.

## Features

This integration provides comprehensive control and monitoring of your Voltalis devices through multiple entity types:

### Climate Control (for heating devices)
- Full thermostat control with HVAC modes (Off, Heat, Auto)
- Preset modes (Comfort, Eco, Away/Frost Protection, None)
- Target temperature control
- Automatic and manual programming modes
- Advanced service actions for quick boost and timed manual mode

### Sensors
- **Energy Consumption**: Today's energy (in Wh), with a one-hour delay, plus energy and cost statistics for the Energy dashboard
- **Connection Status**: Check if devices are online and connected
- **Current Mode**: View the active operating mode (Comfort, Eco, Frost Protection, etc.)
- **Programming Type**: See which programming is active (Manual, Default, User, Quick)

### Controls
- **Device Preset Selector**: Quickly change individual device mode (Auto, Comfort, Eco, Frost Protection, Temperature, On, Off)
- **Program Selector**: Select global programs that apply to all devices (No Program, Long Leave, Short Leave, Boost)
- **Device Switch**: Turn devices on or off
- **Load Shedding Pause**: Stop a Voltalis load shedding for 6 hours, at most once every 12 hours

### Use Cases

- **Lower your bill**: switch to eco mode during peak hours, with the current tariff sensor as a trigger
- **Heat when it matters**: boost the bathroom before you wake up, or the living room when you come home
- **Leave without thinking about it**: select the "Long Leave" program when the alarm is armed for the holidays
- **Follow your consumption**: compare your heaters in the Energy dashboard, hour by hour, and see what they cost together
- **Be warned**: get a notification when a device loses its connection to Voltalis

See [Usage in Automations](#usage-in-automations) for examples.

## Installation

### Prerequisites

Before installing this integration, you need:

- A valid Voltalis account (the email and password you use to connect to the Voltalis mobile app or website)
- At least one Voltalis device installed and configured in your home
- Home Assistant 2026.12.3 or newer

### Installation via Home Assistant Marketplace (Recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Marketplace.][marketplace-badge]][marketplace-link]

<details>
  <summary>Click to show installation instructions</summary>

  1. In Home Assistant, go to **Settings** > **Marketplace**
  2. If the integration is not yet listed in the default catalog, connect your GitHub account to the Marketplace (Home Assistant requires it to add a custom repository)
  3. Click on the **⋮** menu in the top-right corner and select **Custom repositories**
  4. Add this repository URL: `https://github.com/ppaglier/voltalis-homeassistant`
  5. Set category to **Integration**
  6. Search for "Voltalis" in the Marketplace and click **Install**
  7. Restart Home Assistant
</details>

### Installation via HACS (Legacy)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.][hacs-badge]][hacs-link]

<details>
  <summary>Click to show installation instructions</summary>

  1. Make sure you have [HACS](https://hacs.xyz/) installed in your Home Assistant instance
  2. In Home Assistant, go to **HACS** > **Integrations**
  3. Click on the **⋮** menu in the top-right corner and select **Custom repositories**
  4. Add this repository URL: `https://github.com/ppaglier/voltalis-homeassistant`
  5. Set category to **Integration**
  6. Click **Add**
  7. Search for "Voltalis" in HACS and click **Download**
  8. Restart Home Assistant
</details>

### Manual Installation

<details>
  <summary>Click to show manual installation instructions</summary>

  1. Download the latest release from the [releases page](https://github.com/ppaglier/voltalis-homeassistant/releases)
  2. Extract the `custom_components/voltalis` folder from the archive
  3. Copy the `voltalis` folder to your Home Assistant `custom_components` directory:
    - If the `custom_components` directory doesn't exist, create it in your Home Assistant configuration directory (where `configuration.yaml` is located)
    - The final path should be: `<config_dir>/custom_components/voltalis/`
  4. Restart Home Assistant
</details>

## Configuration

### Adding the Integration

<details>
  <summary>Click to configuration instructions</summary>

  1. In Home Assistant, go to **Settings** > **Devices & Services**
  2. Click on the **+ Add Integration** button
  3. Search for "Voltalis" and select it
  4. Enter your Voltalis credentials:
    - **Email address**: The email address associated with your Voltalis account
    - **Password**: Your Voltalis account password
  5. Click **Submit**
  6. If your Voltalis account manages several sites, choose the site to add

  The integration will validate your credentials and automatically discover all your Voltalis devices.
</details>

### Multiple sites

<details>
  <summary>Click to see how to add several sites of the same account</summary>

  A Voltalis account can manage several sites. Each site is added as a separate entry of the integration, named `email (site id)`, and its site-wide entities belong to a `Voltalis (site id)` device:

  1. Add the integration a first time and choose a site
  2. Add the integration again with the same account: only the sites not configured yet are offered
  3. Repeat for each site

  Entries created before multi-site support are linked to the default site of the account at their first start, and stay on that site afterwards. They are renamed `email (site id)` too, unless you changed their name.
</details>

### Reconfiguration

<details>
  <summary>Click to reconfiguration instructions in case you need to update your credentials</summary>

  1. Go to **Settings** > **Devices & Services**
  2. Find the Voltalis integration
  3. Click on the **⋮** menu and select **Reconfigure**
  4. Enter your new credentials
  5. Click **Submit**
</details>

## Important: Temperature Control Configuration

<details>
  <summary>⚠️ Required Configuration for Temperature Control (Click to expand)</summary>

  ### Prerequisites for Temperature Mode

  Before using the **Temperature preset** or the **climate entity's temperature control**, you must properly configure your heater's physical thermostat in MyVoltalis.

  **Important:** The Voltalis device cannot generate a heating temperature higher than the one set on your heater. For temperature control to work correctly, make sure that your device's thermostat is set to a temperature higher than the one defined in the application.

  ### Configuration Steps

  1. Access your heater's physical thermostat (on the radiator itself)
  2. Set it to the maximum temperature you want to allow (e.g., 25°C or 30°C)
  3. Then use the Voltalis integration or MyVoltalis app to control the target temperature within this range

  ### Visual Guide

  Watch this video guide from MyVoltalis for proper configuration:

  <video controls src="https://myvoltalis.com/assets/A5-CAQOXgYD.mp4" title="guide"></video>

  *Video source: [MyVoltalis](https://myvoltalis.com/assets/A5-CAQOXgYD.mp4)*

  ### What Happens If Not Configured

  If your heater's physical thermostat is set lower than your desired temperature in Home Assistant:
  - The temperature control will not work as expected
  - Your heater will cap at its physical thermostat setting
  - You won't achieve the target temperature set in the app

</details>


## Entities

The integration creates different entities depending on the device type and capabilities:

### Climate Entity

<details>
  <summary>Climate Entity (Heating Devices Only)</summary>

  - **Entity ID**: `climate.<device_name>` (e.g: `climate.bedroom` or `climate.towel_dryer`)
  - **Type**: Climate (Thermostat)
  - **HVAC Modes**:
    - `Off`: Turn off the device
    - `Heat`: Manual heating mode
    - `Auto`: Automatic programming mode (follows user or default schedule)
  - **Preset Modes**: Comfort, Eco, Away/Frost Protection, None (off, or a target temperature), depending on device capabilities
  - **Temperature Control**: Set target temperature (7-30°C, 0.5°C steps)
    - ⚠️ **Important**: Before using temperature control, ensure your heater's physical thermostat is set higher than your desired target temperature. See the [Temperature Control Configuration](#important-temperature-control-configuration) section above.
  - **Features**:
    - Turn on/off
    - Change HVAC mode
    - Set preset mode
    - Adjust target temperature (if supported)
  - **Update Frequency**: Every 1 minute
</details>

### Water Heater Entity

<details>
  <summary>Water Heater Entity (Water Heating Devices Only)</summary>

  - **Entity ID**: `water_heater.<device_name>` (e.g: `water_heater.water_heater`)
  - **Type**: Water Heater
  - **Operation Modes**:
    - `Off`: The water heater is turned off (no heating allowed)
    - `On`: The water heater is allowed to operate (not a forced heating mode). If the device is behind a peak/off-peak (HP/HC) relay, it will only heat when the relay allows it. This mode does not override the relay or force heating.
    - `Auto`: Voltalis manages the water heater's on/off state according to its own schedule. However, if the device is behind a HP/HC relay, the relay always has priority: Voltalis can only allow or prevent heating when the relay is closed (off-peak). Voltalis cannot force the water heater to heat during peak hours if the relay is open.
    - `Away`: The water heater is turned off for an absence. Leaving the away mode restores the previous operation mode.
  - **Features**:
    - Turn on/off
    - Change operation mode
    - Turn the away mode on or off (`water_heater.set_away_mode`). It is kept after a restart of Home Assistant
  - **Update Frequency**: Every 1 minute
</details>


### Sensors

<details>
  <summary>Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_daily_energy` (e.g: `sensor.bedroom_daily_energy`)
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the device's daily energy consumption, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Always provided
</details>

<details>
  <summary>Peak Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_daily_energy_peak` (e.g: `sensor.bedroom_daily_energy_peak`)
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the device's daily energy consumption during peak hours, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Off-Peak Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_daily_energy_off_peak` (e.g: `sensor.bedroom_daily_energy_off_peak`)
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the device's daily energy consumption during off-peak hours, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Health Status Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_health_status` (e.g: `sensor.bedroom_health_status`)
  - **Type**: Diagnostic enum sensor
  - **Device Class**: Enum
  - **States**: `Connected`, `Disconnected`, `Test in progress`, `No consumption detected`, `Communication error`
  - **Description**: Indicates the device health status
  - **Availability**: Created when health data is available
  - **Update Frequency**: Every 1 minute
</details>

<details>
  <summary>Current Mode Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_current_mode` (e.g: `sensor.bedroom_current_mode`)
  - **Type**: Enum sensor
  - **Device Class**: Enum
  - **States**: `Comfort`, `Eco`, `Frost Protection`, `Temperature`, `On`, `Off`
  - **Description**: Shows the current operating mode of the device
  - **Availability**: Created when the device has a current mode
  - **Icon**: Changes dynamically based on the current mode
  - **Update Frequency**: Every 1 minute
</details>

<details>
  <summary>Programming Sensor</summary>

  - **Entity ID**: `sensor.<device_name>_programming` (e.g: `sensor.bedroom_programming`)
  - **Type**: Diagnostic enum sensor
  - **Device Class**: Enum
  - **States**: `Manual`, `Default`, `User`, `Quick`
  - **Description**: Indicates which type of programming is currently active
  - **Icon**: Changes dynamically based on the programming type
  - **Availability**: Created when the device has a programming type. Disabled by default: enable it in the settings of the entity
  - **Update Frequency**: Every 1 minute
</details>

### System Sensors

The site-wide sensors belong to the **Voltalis** device. If your Voltalis account manages several sites, this device is named `Voltalis (<site_id>)` and the entity IDs below start with `voltalis_<site_id>_` (e.g: `sensor.voltalis_1234_live_power`).

<details>
  <summary>Live Power Sensor</summary>

  - **Entity ID**: `sensor.voltalis_live_power`
  - **Type**: Power sensor with measurement state class
  - **Unit**: W (Watts)
  - **Device Class**: Power
  - **State Class**: Measurement
  - **Description**: Shows the near real-time total power consumption across all your Voltalis devices
  - **Update Frequency**: Every 10 minutes (at :00, :10, :20, :30, :40, :50 of each hour)
  - **Note**: This sensor aggregates the live consumption of all devices managed by Voltalis
</details>

<details>
  <summary>Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.voltalis_daily_energy`
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the site's daily energy consumption, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Always provided
</details>

<details>
  <summary>Peak Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.voltalis_daily_energy_peak`
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the site's daily energy consumption during peak hours, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Off-Peak Daily Energy Sensor</summary>

  - **Entity ID**: `sensor.voltalis_daily_energy_off_peak`
  - **Type**: Energy sensor
  - **Unit**: Wh (Watt-hours)
  - **Device Class**: Energy
  - **Description**: Shows the site's daily energy consumption during off-peak hours, up to the last completed hour. **It is not real time**: it lags by 1 h 05 to 2 h 05, because Voltalis publishes the consumption of an hour once that hour has ended. Use the live power sensor for real time.
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Load Shedding Pause Available From Sensor</summary>

  - **Entity ID**: `sensor.voltalis_load_shedding_pause_available_from`
  - **Type**: Date and time sensor
  - **Description**: Date from which the [load shedding pause button](#button-entities) can be used again. The button is available if this date is in the past, or if the state is "Unknown" (the button was never used).
</details>

### Energy Contract Sensors

The integration also provides sensors related to your energy contract. `<contract_name>` is the name of the contract, followed by its power and its type (e.g: `sensor.contract_1_3_kva_peak_off_peak_subscribed_power`):

<details>
  <summary>Subscribed Power Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_subscribed_power` (e.g: `sensor.my_contract_subscribed_power`)
  - **Type**: Apparent power sensor
  - **Unit**: kVA (Kilovolt-ampere)
  - **Device Class**: Apparent Power
  - **Description**: Shows your subscribed power level from your energy contract
  - **Icon**: `mdi:meter-electric`
  - **Update Frequency**: Updates when contract data changes
</details>

<details>
  <summary>Current Tariff Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_current_tariff` (e.g: `sensor.my_contract_current_tariff`)
  - **Type**: Enum sensor
  - **States**: `Base`, `Peak`, `Off-Peak`
  - **Description**: Indicates the current pricing period of your energy contract
  - **Icon**: Changes dynamically based on the current mode
    - Base: `mdi:sort-calendar-today`
    - Peak: `mdi:sort-calendar-descending`
    - Off-Peak: `mdi:sort-calendar-ascending`
  - **Availability**: Provided for Peak/Off-Peak contracts
  - **Update Frequency**: Every 1 minute (automatically switches based on your contract's peak/off-peak hours)
</details>

<details>
  <summary>Base kWh Price Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_kwh_price` (e.g: `sensor.my_contract_kwh_price`)
  - **Type**: Price sensor
  - **Unit**: € (Euro) per kWh
  - **Description**: Shows the kWh price for a Base contract
  - **Availability**: Provided for Base contracts
</details>

<details>
  <summary>Current kWh Price Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_kwh_current_price` (e.g: `sensor.my_contract_kwh_current_price`)
  - **Type**: Price sensor
  - **Unit**: € (Euro) per kWh
  - **Description**: Shows the current price per kWh based on the current tariff
  - **Icon**: `mdi:currency-eur`
  - **Update Frequency**: Every 1 minute (updates automatically when switching between peak/off-peak)
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Peak kWh Price Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_kwh_peak_price` (e.g: `sensor.my_contract_kwh_peak_price`)
  - **Type**: Price sensor
  - **Unit**: € (Euro) per kWh
  - **Description**: Shows the price per kWh during peak hours
  - **Icon**: `mdi:currency-eur`
  - **Update Frequency**: Updates when contract data changes
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

<details>
  <summary>Off-Peak kWh Price Sensor</summary>

  - **Entity ID**: `sensor.<contract_name>_kwh_off_peak_price` (e.g: `sensor.my_contract_kwh_off_peak_price`)
  - **Type**: Price sensor
  - **Unit**: € (Euro) per kWh
  - **Description**: Shows the price per kWh during off-peak hours
  - **Icon**: `mdi:currency-eur`
  - **Update Frequency**: Updates when contract data changes
  - **Availability**: Provided for Peak/Off-Peak contracts
</details>

### Select Entities

<details>
  <summary>Device Preset Select</summary>

  - **Entity ID**: `select.<device_name>_preset` (e.g: `select.bedroom_preset`)
  - **Type**: Select
  - **Options**: Auto, On (if available), Comfort, Eco, Frost Protection, Temperature, Off
  - **Description**: Allows quick switching between different operating modes for an individual device
  - **Icon**: Changes dynamically based on the selected preset
  - **Features**:
    - **Auto**: Returns device to automatic programming (managed by Voltalis)
    - **On**: Turns device on in normal mode (if supported)
    - **Comfort/Eco/Frost Protection**: Activates the selected preset mode indefinitely
    - **Temperature**: Uses the current target temperature setting
      - ⚠️ **Important**: Before using this preset, ensure your heater's physical thermostat is properly configured. See the [Temperature Control Configuration](#important-temperature-control-configuration) section above.
    - **Off**: Turns the device off
  - **Update Frequency**: Every 1 minute
</details>

<details>
  <summary>Program Select</summary>

  - **Entity ID**: `select.voltalis_program` (`select.voltalis_<site_id>_program` if your account manages several sites)
  - **Type**: Select
  - **Description**: Allows you to select global programs that apply to all devices (No Program, Long Leave, Short Leave, Boost, or other programs created in the Voltalis application)
  - **Icon**: `mdi:calendar-clock`
  - **Update Frequency**: Updates when program changes
  - **Same names**: if several programs have the same name, the ones created last are followed by their number, for example `Night (#42)`
  - **Note**: Only one global program can be active at a time. Selecting a program may override individual device settings.
</details>

### Switch Entities

<details>
  <summary>Device Switch</summary>

  - **Entity ID**: `switch.<device_name>_device_switch` (e.g: `switch.bedroom_device_switch`)
  - **Type**: Switch
  - **Description**: Simple on/off control for the device
  - **Features**:
    - **Turn On**: Activates the device in manual mode with the On mode if the device has it, otherwise with the Comfort mode
    - **Turn Off**: Deactivates the device in manual mode while maintaining the current mode settings
  - **Use Cases**:
    - Quick on/off control in automations
    - Simple device power management
    - Integration with voice assistants ("Turn on the bedroom heater")
  - **Update Frequency**: Every 1 minute
</details>

### Button Entities

<details>
  <summary>Load Shedding Pause Button</summary>

  - **Entity ID**: `button.voltalis_pause_load_shedding_6_h`
  - **Type**: Button
  - **Description**: Stops the load shedding ("délestage" or "modulation") in progress on the whole site, like the "Annuler une modulation en cours" button of MyVoltalis
  - **Pause duration: 6 hours.** According to the Voltalis user manual, your home is not modulated for the next 6 hours. Load shedding then resumes on its own.
  - **Limit: once every 12 hours.** After a press, the button is greyed out ("Unavailable") for 12 hours, then enabled again on its own. An automation that presses it in the meantime does nothing. The `sensor.voltalis_load_shedding_pause_available_from` sensor gives the date of the next possible press. If Voltalis cannot be reached, you can try again after 5 minutes.
  - **Why this limit**: load shedding is the purpose of the Voltalis service. Its [terms of use](https://voltalis.com/cgu) (in French) let you interrupt it at any time, but ask for a reasonable use, and an abusive use can lead to the termination of your contract. Do not automate this button to avoid every load shedding.
  - **Note**: Voltalis does not tell whether a load shedding is in progress, so the button is also available when there is none.
</details>

<details>
  <summary>Load Shedding Data Button</summary>

  - **Entity ID**: `button.voltalis_record_load_shedding_data`
  - **Type**: Button (diagnostic)
  - **Description**: Writes the raw Voltalis data in the logs, to [help us detect load shedding](#help-us-detect-load-shedding). It does not stop the load shedding, and does not use the 12 hours of the pause button
  - **Availability**: only exists when the [**Log Level**](#advanced-settings) option of the entry is `debug`
</details>

## How Data Is Updated

The integration asks the Voltalis servers for the data at regular intervals: they do not send anything by themselves.

| Data | Update |
|---|---|
| Devices, programs | Every minute, and right after an action on them |
| Connection status | Every minute |
| Live power | Every 10 minutes |
| Energy | Every hour, at the fifth minute |
| Energy contract | Every day |

- A change made to a device or a program in the Voltalis application therefore appears within one minute.
- A device added to your Voltalis account appears by itself within one minute. Its connection status is added once Voltalis gives it, and its energy at the next hour.
- If you turn off **Enable polling for changes** in the system options of the entry, use the `homeassistant.update_entity` action to update the data. Do not do it more often than the table above: Voltalis could limit your account.

## Energy Dashboard

The integration publishes hourly **statistics** for the Home Assistant Energy dashboard, including up to one year of history. They are statistics, not entities: look for them by name in the dashboard settings.

| Statistic | Content |
|---|---|
| `Voltalis energy` (and `(peak)` / `(off-peak)`) | Energy of all your Voltalis devices, per hour (Wh) |
| `Voltalis energy cost` (and `(peak)` / `(off-peak)`) | Cost of that energy, per hour (€), at your contract's current prices |
| `<device> energy` (and `(peak)` / `(off-peak)`) | Energy of each device, per hour (Wh) |

To set it up, go to **Settings** → **Dashboards** → **Energy**:

1. In **Electricity grid**, add a consumption source and choose `Voltalis energy`. On a Peak/Off-Peak contract, add `Voltalis energy (peak)` and `Voltalis energy (off-peak)` instead, as two sources.
2. For the cost of each source, choose the option that uses an entity tracking the total costs, and pick the matching `Voltalis energy cost` statistic.
3. In **Individual devices**, add the `<device> energy` statistics.

Voltalis publishes each hour once it has ended, and the integration reads it at the fifth minute of the next hour: the last hour shown ended 1 h 05 to 2 h 05 ago. Hours missed while Home Assistant was stopped are added at the next update. The "Energy today (1 h delay)" sensors show the same data for the current day, with the same delay.

## Troubleshooting

### Authentication Errors

If you encounter authentication errors:

1. Verify your credentials are correct by logging into the [Voltalis website](https://www.voltalis.com)
2. Home Assistant asks you to sign in again when Voltalis refuses your credentials. You can also [reconfigure](#reconfiguration) the integration at any time
3. If the problem persists, remove the integration and add it again

### Devices Not Showing Up

If your devices are not appearing:

1. Make sure your devices are properly configured in the Voltalis mobile app
2. Check that your devices are online and connected in the Voltalis app
3. Wait for a minute: new devices are added automatically
4. If issues persist, check the Home Assistant logs for error messages: a device whose data are invalid is left out, with a warning

### Removing an Old Device

A device removed from your Voltalis account stays in Home Assistant, as unavailable: Voltalis can also leave it out for a while, and deleting it would lose its settings. To delete it, open its page in **Settings** > **Devices & Services**, then choose **⋮** > **Delete**. Home Assistant refuses to delete a device that is still in use.

### The Site Was Not Found

When it starts, the integration creates a repair in **Settings** if your Voltalis account no longer manages the site of an entry, for example after a move. [Reconfigure](#reconfiguration) the entry with the account that manages this site, or remove the entry.

### Connection Issues

If you experience connection problems:

1. Check your internet connection
2. Verify that Home Assistant can access external services
3. Check the Home Assistant logs for specific error messages related to Voltalis

### Viewing Logs

To view detailed logs for troubleshooting:

1. Go to **Settings** > **System** > **Logs**
2. Search for "voltalis" to filter relevant log entries
3. You can also enable debug logging by adding this to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.voltalis: debug
```

### Downloading the Diagnostics

To [report an issue](https://github.com/ppaglier/voltalis-homeassistant/issues), attach the diagnostics of the integration:

1. Go to **Settings** > **Devices & Services** > **Voltalis**
2. Next to your entry, choose **⋮** > **Download diagnostics**

The file holds the options, the last data received from Voltalis and the last errors. Your credentials, your site number, your energy supplier and the names of your devices, programs and contract are hidden. It still holds your consumption, the power, prices and hours of your contract, and the internal numbers of your devices, programs and contract: read it before you share it.

### Help Us Detect Load Shedding

The integration cannot tell yet when a load shedding is in progress. If you notice one, you can help us find out:

1. Set the **Log Level** option of the integration to `debug` before the load shedding
2. During the load shedding, press the **Record load shedding data** button, which appears with the `debug` level. The integration reads the raw Voltalis data, one request at a time, so the press takes 10 seconds or more. If you also want to pause the load shedding, do it **afterwards**
3. Download the full logs and copy the lines that contain `Load shedding capture`
4. Read them again before sharing them: they contain the names of your devices and internal Voltalis identifiers, but neither your password nor your access token
5. Post them in [issue 97](https://github.com/ppaglier/voltalis-homeassistant/issues/97)

## Known Limitations

- **Energy is not real time**: Voltalis publishes each hour once it has ended. Only the live power is close to real time, for the whole site.
- **Only the devices managed by Voltalis are measured**: the integration does not show the consumption of the rest of your home.
- **A target temperature cannot exceed the physical thermostat** of the heater. See [Temperature Control Configuration](#important-temperature-control-configuration).
- **The water heater cannot be forced to heat**: a peak/off-peak relay always has priority.
- **Load shedding in progress is not detected**: Voltalis does not tell it.
- **An internet connection is required**: the devices cannot be controlled locally.
- **Costs use the current prices of your contract**, also for the imported history.
- **During a temporary setting, a quick boost is limited** to 2°C above the default comfort temperature: Voltalis does not tell a boost from another temporary setting.

## Removal

To remove the Voltalis integration:

1. Go to **Settings** > **Devices & Services**
2. Find the Voltalis integration
3. Click on the **⋮** menu and select **Delete**
4. Confirm the deletion

All entities and devices associated with the integration will be removed from Home Assistant.

If you also want to remove the integration files:

1. Remove the repository from **Settings** > **Marketplace** (or **HACS**), or manually delete the `voltalis` folder inside your Home Assistant `custom_components` directory
2. Restart Home Assistant

## Data Privacy

This integration communicates directly with the Voltalis API using your credentials. Your credentials are stored in clear text in the `.storage` folder of Home Assistant. This is a limitation of Home Assistant, which does not offer encrypted storage to integrations: protect the access to this folder and to your backups. No data is sent to any third party other than Voltalis's official servers.

## Supported Devices

This integration supports the heaters and the water heaters managed by Voltalis. The other types of devices are ignored:

- **Voltalis Modulator (Wire)**: Connected heating modulators for wire-controlled heaters
  - Provides: Climate entity, all device sensors, device preset selector, device switch
- **Voltalis Modulator (Relay)**: Connected heating modulators for relay-controlled heaters
  - Provides: Climate entity, all device sensors, device preset selector, device switch
- **Water Heaters**: Water heating devices with Voltalis modulators
  - Provides: Water heater entity, all device sensors, device preset selector, device switch

All devices provide energy consumption and connection status monitoring. Heating devices additionally provide full climate control with thermostat functionality. A global program selector is also available to control all devices simultaneously with predefined programs (No Program, Long Leave, Short Leave, Boost, or other programs created in the Voltalis application).

## Service Actions

The integration provides advanced service actions for climate entities to enable sophisticated automations:

### Set Manual Mode

Service: `voltalis.set_manual_mode`

Set the device to manual mode with a specific preset or temperature for a defined duration or indefinitely.

**Parameters:**
- `preset_mode` (optional): The preset mode to apply (`comfort`, `eco`, `away` for frost protection, or `none` to turn the device off), depending on device capabilities
- `temperature` (optional): Target temperature in Celsius, within the limits of the [options](#temperature-settings). If set, the device will use temperature mode
- `duration_hours` (optional): How long to stay in manual mode (in hours, fractions allowed, e.g. `1.5` for 1 h 30). If not specified, stays in manual mode until further notice

**Examples:**

```yaml
# Set to Comfort mode for 3 hours
service: voltalis.set_manual_mode
target:
  entity_id: climate.living_room_heater
data:
  preset_mode: comfort
  duration_hours: 3

# Set to 21°C indefinitely
service: voltalis.set_manual_mode
target:
  entity_id: climate.bedroom_heater
data:
  temperature: 21

# Set to Eco mode with custom temperature for 5 hours
service: voltalis.set_manual_mode
target:
  entity_id: climate.kitchen_heater
data:
  preset_mode: eco
  temperature: 19.5
  duration_hours: 5
```

### Disable Manual Mode

Service: `voltalis.disable_manual_mode`

Return the device to automatic planning mode (user or default schedule).

**Example:**

```yaml
service: voltalis.disable_manual_mode
target:
  entity_id: climate.living_room_heater
```

### Set Quick Boost

Service: `voltalis.set_quick_boost`

Quickly boost heating for a short period. Useful for rapid heating before arriving home.

**Parameters:**
- `temperature` (optional): Target temperature for boost mode. Within the limits of the [options](#temperature-settings). If not specified, uses comfort mode (or on mode), or raises the target by 2°C (to 2°C above the default comfort temperature at least) if the device is in temperature mode or has neither of these two modes. During a temporary setting, such as another boost, the increases do not add up: the target only goes up to 2°C above the default comfort temperature
- `duration_hours` (optional): How long to boost heating (in hours, fractions allowed, e.g. `0.5` for 30 min). Default is 2 hours

**Examples:**

```yaml
# Quick 2-hour boost
service: voltalis.set_quick_boost
target:
  entity_id: climate.living_room_heater

# Boost to 23°C for 1 hour
service: voltalis.set_quick_boost
target:
  entity_id: climate.bathroom_heater
data:
  temperature: 23
  duration_hours: 1
```

### Usage in Automations

These service actions are particularly useful for creating automations:

```yaml
automation:
  # Boost heating when arriving home
  - alias: "Boost heating on arrival"
    trigger:
      - platform: zone
        entity_id: person.john
        zone: zone.home
        event: enter
    action:
      - service: voltalis.set_quick_boost
        target:
          entity_id: climate.living_room_heater
        data:
          duration_hours: 2

  # Set eco mode at night
  - alias: "Night eco mode"
    trigger:
      - platform: time
        at: "22:00:00"
    action:
      - service: voltalis.set_manual_mode
        target:
          entity_id: climate.bedroom_heater
        data:
          preset_mode: eco
          duration_hours: 8

  # Return to auto mode in the morning
  - alias: "Morning auto mode"
    trigger:
      - platform: time
        at: "06:00:00"
    action:
      - service: voltalis.disable_manual_mode
        target:
          entity_id: climate.bedroom_heater

  # Save energy during peak hours
  - alias: "Eco during peak hours"
    trigger:
      - platform: state
        entity_id: sensor.my_contract_6_kva_peak_off_peak_current_tariff
        to: "peak"
    action:
      - service: voltalis.set_manual_mode
        target:
          entity_id: climate.living_room_heater
        data:
          preset_mode: eco

  - alias: "Back to the planning during off-peak hours"
    trigger:
      - platform: state
        entity_id: sensor.my_contract_6_kva_peak_off_peak_current_tariff
        to: "off-peak"
    action:
      - service: voltalis.disable_manual_mode
        target:
          entity_id: climate.living_room_heater

  # Select the "Long Leave" program when the alarm is armed for the holidays
  - alias: "Voltalis on holiday"
    trigger:
      - platform: state
        entity_id: alarm_control_panel.home
        to: "armed_vacation"
    action:
      - service: select.select_option
        target:
          entity_id: select.voltalis_program
        data:
          option: "quicksettings-longleave"

  # Be warned when a device is disconnected
  - alias: "Voltalis device disconnected"
    trigger:
      - platform: state
        entity_id: sensor.bedroom_health_status
        to: "nok"
        for: "00:15:00"
    action:
      - service: notify.notify
        data:
          message: "The bedroom heater is no longer connected to Voltalis"
```

## Configuration Options

You can customize the integration behavior through the configuration options menu:

1. Go to **Settings** > **Devices & Services**
2. Find the **Voltalis** integration
3. Click on **Configure** (or the three dots menu > **Configure**)

### Available Options

#### Temperature Settings

Customize default temperatures for different operating modes:

- **Climate Minimum Temperature** (default: 7.0°C)
  - The lowest temperature you can set for your heating devices
  - Useful if you want to prevent temperatures from going too low

- **Climate Maximum Temperature** (default: 30.0°C)
  - The highest temperature you can set for your heating devices
  - Useful if you want to limit maximum heating temperature

- **Default Temperature** (default: 18.0°C)
  - The temperature used when no specific mode is selected

- **Default Away Temperature** (default: 7.0°C)
  - The temperature used in away/frost protection mode
  - Prevents freezing while you're away

- **Default Eco Temperature** (default: 15.5°C)
  - The temperature used when eco mode is activated
  - Balances comfort and energy savings

- **Default Comfort Temperature** (default: 21.0°C)
  - The temperature used when comfort mode is activated
  - Your preferred comfortable temperature

- **Default Water Heater Temperature** (default: 55.0°C)
  - The target temperature for water heater devices
  - ⚠️ Minimum recommended: 55°C to prevent bacterial growth (Legionella)

#### Advanced Settings

- **Log Level** (default: warning)
  - Control the verbosity of logs in Home Assistant
  - Options: `debug`, `info`, `warning`, `error`, `critical`
  - Useful for troubleshooting issues or debugging
  - Each entry (site) has its own level. A level set for `custom_components.voltalis` in Home Assistant (`logger` in `configuration.yaml`, or **Enable debug logging**) replaces it for every entry

### Example Use Cases

**Warmer home preset:**
- Comfort: 22°C
- Eco: 17°C
- Away: 10°C

**Energy-saving preset:**
- Comfort: 19°C
- Eco: 14°C
- Away: 7°C

**Large temperature range:**
- Min: 5°C
- Max: 28°C

## Inspirations

This project was inspired by and built upon the work of:

- [ha-voltalis from jdelahayes](https://github.com/jdelahayes/ha-voltalis)
- [ha-addons from zaosoula](https://github.com/zaosoula/ha-addons)
- [flashbird-homeassistant from gorfo66](https://github.com/gorfo66/flashbird-homeassistant)

## Contributing

Contributions are welcome! Please make sure to follow the [Contribution guidelines](CONTRIBUTING.md) to open an issue or submit a pull request. Issues not conforming to the guidelines may be closed immediately.

## License

This project is [MIT licensed](LICENSE).
