# Contributing

We would love for you to contribute and help make it even better than it is today! As a contributor, here are the guidelines we would like you to follow.

## Table of Contents

- [Getting Started](#getting-started)
- [Contributing via Fork](#contributing-via-fork)
- [Development Workflow](#development-workflow)
- [Code Quality](#code-quality)
- [Testing](#testing)
- [Commits and Pull Requests](#commits-and-pull-requests)
- [Release Process](#release-process)

## Getting Started

Before your first change, read the [Developer Guide](DEV_GUIDE.md) and the [architecture](docs/architecture.md).

### Prerequisites

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) (dependency management; `uv python install 3.14` installs Python if needed)
- A Home Assistant instance for testing (optional but recommended)

### Local Setup

1. Clone the repository:

```bash
git clone https://github.com/ppaglier/voltalis-homeassistant.git
cd voltalis-homeassistant
```

2. Install dependencies:

```bash
uv sync
```

3. Verify the setup:

```bash
uv run task lint
uv run task typecheck
uv run task test:all
```

## Contributing via Fork

If you don't have direct access to the repository, you can contribute by forking and submitting a pull request:

### 1. Fork the Repository

Click the "Fork" button on GitHub to create your own copy of the repository.

### 2. Clone Your Fork

```bash
git clone https://github.com/YOUR_USERNAME/voltalis-homeassistant.git
cd voltalis-homeassistant
```

### 3. Add Upstream Remote

To keep your fork in sync with the original repository:

```bash
git remote add upstream https://github.com/ppaglier/voltalis-homeassistant.git
```

### 4. Create a Feature Branch

```bash
git checkout -b feature/my-feature
```

### 5. Keep Your Fork Updated

Before starting work, sync with upstream:

```bash
git fetch upstream
git checkout dev
git merge upstream/dev
```

### 6. Make Your Changes

Follow the [Development Workflow](#development-workflow) section below.

### 7. Push and Create a Pull Request

```bash
git push origin feature/my-feature
```

Then go to your fork on GitHub and click "Create Pull Request". Target the `dev` branch.

## Development Workflow

### Run Tests

```bash
# Unit tests only
uv run task test:unit

# Integration tests only
uv run task test:integration

# E2E tests only
uv run task test:e2e

# All tests (with coverage)
uv run task test:cov

# Check for tests without markers
uv run task test:miss
```

### Code Quality

Before committing, ensure your code passes all checks:

```bash
# Linting
uv run task lint

# Fix linting issues automatically
uv run task lint:fix

# Format check
uv run task format

# Fix formatting automatically
uv run task format:fix

# Type checking
uv run task typecheck
```

### Recommended Workflow

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make your changes
3. Format and fix issues:
   ```bash
   uv run task format:fix
   uv run task lint:fix
   ```
4. Run tests:
   ```bash
   uv run task test:all
   ```
5. Type check:
   ```bash
   uv run task typecheck
   ```
6. Commit your changes with a clear message
7. Push and create a Pull Request

## Code Quality

### Type Safety

- **All code must have type hints.** Mypy is configured in strict mode.
- Use Python 3.14+ syntax where applicable.

### Line Length

- Keep lines under 120 characters.

### Docstrings

- Add docstrings to public functions, classes, and modules.
- Follow standard Python docstring conventions.

### Imports

- Keep imports organized: stdlib → third-party → local
- Use absolute imports (no relative imports from custom_components)

## Testing

### Test Markers

All tests **must** be marked with one of these pytest markers:
- `@pytest.mark.unit` - Unit tests for lib layer (domain, application, helpers)
- `@pytest.mark.integration` - Integration tests for infrastructure providers
- `@pytest.mark.e2e` - End-to-end tests for Home Assistant integration

Example:

```python
@pytest.mark.unit
def test_device_builder_creates_valid_device() -> None:
    """Test that DeviceBuilder creates a valid Device."""
    # ...

@pytest.mark.integration
async def test_voltalis_provider_fetches_devices() -> None:
    """Test that VoltalisProvider can fetch devices from API."""
    # ...

@pytest.mark.e2e
async def test_climate_entity_setup() -> None:
    """Test that climate entities are created for heater devices."""
    # ...
```

### Coverage Requirements

- **Minimum 95%** test coverage required.
- Use `uv run task test:cov` to verify.

### Writing Tests

1. **Unit tests**: Focus on lib layer handlers, domain models, and business logic. Use stubs for dependencies.
2. **Integration tests**: Test providers against real HTTP mocks (MockHttpServer).
3. **E2E tests**: Test full Home Assistant flows using HomeAssistantFixture.

See [custom_components/voltalis/lib/application/devices_management/tests](custom_components/voltalis/lib/application/devices_management/tests) for examples of good fixtures.

## Commits and Pull Requests

### Commit Messages

- Use clear, descriptive messages: `"feat: add preset mode support for climate entities"`
- Reference issues when applicable: `"fix: resolve 401 retry logic (#42)"`

### Pull Request Guidelines

1. **Keep PRs focused and reviewable.** Break large changes into smaller PRs.
2. **Add a description** explaining what changed and why.
3. **Reference related issues** if applicable.
4. **Ensure all CI checks pass** (tests, lint, type check).

## Release Process

### Versioning

We follow **Semantic Versioning** (MAJOR.MINOR.PATCH):
- `MAJOR`: Breaking changes to Home Assistant compatibility or API
- `MINOR`: New features (backwards compatible)
- `PATCH`: Bug fixes

### Release Workflow

This section is the only reference for releases. Follow it step by step, even when a previous release looks like a
good model.

| | Release candidate | Stable release |
|---|---|---|
| Version and tag | `0.X.Y-rc.N` | `0.X.Y` |
| Released from | `dev` | `main` |
| GitHub flag | Pre-release | Latest |

The tag is the exact version, **without** a `v` prefix.

#### 1. Bump the version

Every PR into `dev` or `main` must change the version: the `check-version-bump` check fails otherwise. Bump it in the
PR that brings the change, or in a `release/0.X.Y` branch when the release has no other change. Three files hold it:

- `custom_components/voltalis/manifest.json`
- `pyproject.toml`
- `uv.lock`, updated by running `uv lock`

#### 2. Merge

1. Open the PR into `dev`, never directly into `main`.
2. Wait for the five required checks: `test`, `lint`, `check-version-bump`, `validate-hacs` and `validate-hassfest`.
   On a PR from a first-time contributor, a maintainer must approve the workflows after **each** push.
   A documentation-only PR stays blocked: `test` and `lint` do not run on it, and `check-version-bump` fails without a
   new version. A maintainer has to bypass the checks to merge it.
3. Squash-merge into `dev`. The squash commit follows the [commit message](#commit-messages) rules and credits the
   authors with `Co-authored-by`.
4. **Stable release only**: open a PR from `dev` to `main`, and merge it with a merge commit once the checks pass.

`dev` and `main` require signed commits. GitHub blocks a PR that contains an unsigned one, even for a squash merge: the author
signs it, or a maintainer decides to bypass the rule.

#### 3. Write the notes

Copy the [release template](.github/release_template.md) and fill it in from the changes since the previous release:

```bash
git fetch origin --tags
git log --oneline <previous tag>..origin/dev    # origin/main for a stable release
```

#### 4. Publish

Publish from the exact merge commit, whose checks passed:

```bash
# Release candidate
gh release create 0.X.Y-rc.N --prerelease --latest=false --target <merge commit on dev> \
  --title "0.X.Y-rc.N: Short summary" --notes-file <notes file>

# Stable release
gh release create 0.X.Y --latest --target <merge commit on main> \
  --title "0.X.Y: Short summary" --notes-file <notes file>
```

The [Releases](https://github.com/ppaglier/voltalis-homeassistant/releases) page works too, with the same tag, target,
title and "Set as a pre-release" choice.

#### 5. Check

- [ ] The `Zip Release` workflow succeeded and `voltalis-homeassistant.zip` is attached to the release.
- [ ] The `manifest.json` inside the archive has the released version.
- [ ] The tag points to the merge commit.
- [ ] A release candidate is marked "Pre-release", and the latest stable release is still "Latest".

## Questions?

If you have questions or need help, open an issue or a discussion on GitHub.

Thank you for contributing! 🎉