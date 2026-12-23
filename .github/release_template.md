# Release Template

Template for the title and notes of a release. The steps to publish it are in
[CONTRIBUTING.md](../CONTRIBUTING.md#release-workflow).

## Title

`0.X.Y-rc.N: Short summary` for a release candidate, `0.X.Y: Short summary` for a stable release.

## Notes

```markdown
## What's New

One or two sentences: what this release brings to the user.

### Added
- New feature (thanks @contributor, #123).

### Changed
- **BREAKING**: change that needs an action from the user, and which one.

### Fixed
- What was wrong for the user, and what happens now (#42).

### Please test
- Release candidates only: what testers should try, and the result to expect.

**Full Changelog**: https://github.com/ppaglier/voltalis-homeassistant/compare/<previous tag>...<new tag>
```

## Rules

- The sections follow [Keep a Changelog](https://keepachangelog.com): `Added`, `Changed`, `Deprecated`, `Removed`,
  `Fixed`, `Security`. Leave out the empty ones.
- Write for Home Assistant users: describe the effect, not the code.
- Thank external contributors with their GitHub handle and the PR number.
- Say so when the minimum Home Assistant version changes.
- For a stable release, compare with the previous **stable** release and gather the notes of its release candidates.
