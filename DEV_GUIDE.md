# Developer Guide

This guide provides technical information for developers contributing to the Voltalis Home Assistant integration.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Setting Up Development Environment](#setting-up-development-environment)
- [Running and Debugging](#running-and-debugging)
- [Key Concepts](#key-concepts)
- [Troubleshooting](#troubleshooting)
- [Before Opening a PR](#before-opening-a-pr)

## Architecture Overview

The integration is a thin Home Assistant layer (`apps/home_assistant/`) on top of a
layered library (`lib/`: domain, application, infrastructure).

More detail in `docs/`:

- [Architecture](docs/architecture.md): layers, coordinators, entities, migrations, design choices
- [Energy statistics](docs/energy-statistics.md): how consumption and cost reach the Energy dashboard
- [Voltalis API](docs/voltalis-api.md): vocabulary and endpoints

### Where does my code go?

| I am adding… | Put it in |
|---|---|
| A business rule or a Voltalis concept | `lib/domain/` |
| A use case (read or write) | a handler in `lib/application/`, registered in `VoltalisModule.setup_handlers()` |
| A Voltalis endpoint or field | `VoltalisProvider` + `VoltalisProviderVoltalisApi` + DTO + `VoltalisProviderStub` + `MockVoltalisServer` |
| Periodic polling | a coordinator calling one handler |
| An entity | `apps/home_assistant/entities/` + its platform file + translations (`strings.json`, `translations/en.json`, `translations/fr.json`) + its icon (`icons.json`) |
| A library enum shown to Home Assistant | its enum in `lib/` + both tables in `apps/home_assistant/converters.py` |

Entities never call the provider directly: they go through a handler. `lib/` never imports `homeassistant`
(ruff rule `TID251` fails the lint otherwise), and entities never expose a library enum value as a Home Assistant
value: they convert it with `apps/home_assistant/converters.py`.

## Setting Up Development Environment

### 1. Clone and Install

```bash
git clone https://github.com/ppaglier/voltalis-homeassistant.git
cd voltalis-homeassistant
uv sync
```

### 2. Verify Installation

```bash
uv run task lint
uv run task typecheck
uv run task test:all
```

### 3. Start Home Assistant with Docker

```bash
docker compose up
```

This starts:
- Home Assistant on `http://localhost` (port 80, see `compose.yaml`)
- The integration mounted read-only as a custom component (`/config/custom_components/voltalis`)

### 4. IDE Setup

**VSCode** (recommended):
- Install Python extension
- Install Pylance extension
- Install MyPy extension
- Project will auto-configure from pyproject.toml

**PyCharm**:
- Open the project folder
- PyCharm auto-detects the uv environment (`.venv`)
- Configure run configuration for `uv run task ...`

## Running and Debugging

### Run Tests

```bash
# All tests with coverage
uv run task test:cov

# Specific test category
uv run task test:unit
uv run task test:integration
uv run task test:e2e

# Single test
uv run pytest custom_components/voltalis/lib/application/devices_management/tests/handlers/devices/test_get_devices_handler.py -v

# With debug output
uv run pytest custom_components/voltalis/tests/test_climate.py -v -s
```

### Type Checking

```bash
# Check all types
uv run task typecheck

# Check specific file
mypy custom_components/voltalis/lib/domain/devices_management/devices/device.py
```

### Linting

```bash
# Check all issues
uv run task lint

# Fix issues automatically
uv run task lint:fix

# Check specific file
ruff check custom_components/voltalis/climate.py --fix
```

### Format Code

```bash
# Check formatting
uv run task format

# Fix formatting
uv run task format:fix
```

### Docker Compose

```bash
# Start Home Assistant (detached)
docker compose up -d

# View logs
docker compose logs -f voltalis-homeassistant

# Stop
docker compose down

# Clean volume
docker compose down -v
```

### Debug Home Assistant

Home Assistant is run in the container with the integration mounted. To debug:

1. Check logs: `docker compose logs -f voltalis-homeassistant`
2. Access UI: `http://localhost`
3. Add the Voltalis integration via Settings > Devices & Services
4. Check integration logs in Home Assistant logs

### Print Debugging

Add this to print debug output in tests:

```python
@pytest.mark.unit
def test_something(fixture: DeviceManagementFixture, capsys) -> None:
    """Test with print debugging."""
    print("Debug info here")
    # Test code
    captured = capsys.readouterr()
    print(captured.out)
```

## Key Concepts

### Coordinators

Coordinators in `apps/home_assistant/coordinators/` manage API polling and error recovery:

```python
class VoltalisDeviceCoordinator(BaseVoltalisCoordinator[dict[int, DeviceDto]]):
    async def _get_data(self) -> dict[int, DeviceDto]:
        result = await self._voltalis_module.get_devices_handler.handle()
        return result
```

**Key features**:
- Map `Voltalis*Exception` to `UpdateFailed` (entities become unavailable)
- Start the reauth flow on `VoltalisAuthenticationException`
- Log only what Home Assistant does not: another kind of error during an outage, and unexpected errors
- Notify all subscribed entities

The HTTP client itself re-logs in and retries **once** on a 401. There is no exponential backoff
beyond Home Assistant's own coordinator scheduling. See
[Architecture](docs/architecture.md#coordinators).

### Handlers

Handlers in `lib/application/` implement business logic:

```python
class GetDevicesHandler:
    async def handle(self) -> dict[int, Device]:
        """Fetch and return devices."""
```

Handlers are tested with **unit + integration tests**.

### Entities

Entities in `apps/home_assistant/entities/` connect to Home Assistant:

```python
class VoltalisClimate(ClimateEntity):
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode via coordinator."""
```

Entities are tested with **E2E tests** using HomeAssistantFixture.

A new entity also needs its name in `strings.json` and `translations/`, and its icon in `icons.json`.

### Quality scale

`quality_scale.yaml` tells which [rules of Home Assistant](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
the integration follows. Update it with any change that affects a rule, and check the official list from time to time:
rules are added to it.

### Fixtures

Test fixtures provide DRY, readable test setup:

```python
@pytest.mark.unit
def test_get_devices(fixture: DeviceManagementFixture) -> None:
    # given
    fixture.given_devices([device1, device2])

    # when
    result = await fixture.get_devices_handler.handle()

    # then
    fixture.then_devices_should_be({1: device1, 2: device2})
```

## Troubleshooting

### Lock Issues

```bash
# Resolve again after editing the dependencies in pyproject.toml
uv lock
uv sync

# Rebuild a broken environment
rm -rf .venv
uv sync
```

### Type Check Fails but Tests Pass

This usually means:
- Missing type hints on a function
- Incorrect import path
- Environment mismatch

Run:

```bash
mypy custom_components --show-error-codes
```

### Docker Compose Issues

```bash
# Ensure containers are stopped
docker compose down

# Rebuild images
docker compose build --no-cache

# Start fresh
docker compose up
```

### Test Isolation Issues

If tests fail in CI but pass locally:

```bash
# Run tests in isolation
pytest --forked custom_components/voltalis/tests/

# Clear pytest cache
pytest --cache-clear
```

### Home Assistant Not Loading Integration

1. Check container logs: `docker compose logs voltalis-homeassistant`
2. Ensure manifest.json is valid JSON
3. Check config_flow.py syntax
4. Restart Home Assistant: `docker compose restart voltalis-homeassistant`

## Further Reading

- [Domain-Driven Design basics](https://www.domainlanguage.com/ddd/)
- [Home Assistant integration documentation](https://developers.home-assistant.io/docs/creating_integrations_intro/)
- [Pydantic validation](https://docs.pydantic.dev/latest/)
- [Pytest best practices](https://docs.pytest.org/en/stable/goodpractices.html)

## Before Opening a PR

- [ ] `uv run task lint`, `format`, `typecheck`, `test:miss`, `test:all` and `test:cov:report` (>= 95 %) pass
- [ ] Every new test has one marker: `unit`, `integration` or `e2e`
- [ ] No unique ID or statistic ID changed, or `CUSTOM_SUFFIX_MAPPING` covers the rename
- [ ] User-visible change documented in **both** `README.md` and `README.fr.md`
- [ ] `docs/` updated if the architecture or the energy statistics changed

## Security & Observability Checklist

When adding features, ensure:

### Security
- ✅ Credentials stored in Home Assistant config entries (in clear text in the `.storage` folder: a limitation of Home Assistant, which offers no encrypted storage)
- ✅ Passwords/tokens use `Pydantic.SecretStr` (auto-masked in logs)
- ✅ All API responses validated with Pydantic (unknown fields are ignored)
- ✅ No credentials or tokens logged (even with `%s`)
- ✅ HTTPS enforced for all API calls

### Observability
- ✅ An outage and its end are logged once, by Home Assistant
- ✅ Errors logged with appropriate levels (not all INFO)
- ✅ User-facing errors are actionable (not internal details)
- ✅ No full payload logging (only status codes or error messages), except the temporary load shedding capture, at debug level and on request

### Error Handling
- ✅ Use Voltalis exceptions (VoltalisAuthenticationException, VoltalisConnectionException, etc.)
- ✅ Handle 401 errors with automatic reauth flow
- ✅ Graceful degradation (entities become `unavailable` not crashed)
- ✅ Clear error types mapped in coordinators

See the code for live examples:
- Secure client: [voltalis_client_aiohttp.py](custom_components/voltalis/lib/infrastructure/providers/voltalis_client_aiohttp.py)
- Error handling: [coordinators/base.py](custom_components/voltalis/apps/home_assistant/coordinators/base.py)
- Validation: [voltalis_provider_voltalis_api.py](custom_components/voltalis/lib/infrastructure/providers/voltalis_provider_voltalis_api.py)
