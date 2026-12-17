# uv-pep723-upgrade

A pre-commit hook that updates dependencies in [PEP 723](https://peps.python.org/pep-0723/) inline Python scripts using `uv`.

It finds `# /// script` metadata blocks and delegates dependency updates to:

```bash
uv add --script <file> --upgrade <packages...>
```

The hook does not modify TOML directly.

## Requirements

- Python >= 3.11
- `uv` installed and available in `PATH`

## Installation

Add to `.pre-commit-config.toml`:

```toml
[[repos]]
repo = "https://github.com/Adafede/pre-commit-uv-pep723-upgrade"
rev = "<commit SHA or tag>"  # no release has been tagged yet (pyproject version: 0.0.1)

[[repos.hooks]]
id = "uv-pep723-upgrade"
stages = ["manual"]
```

## Usage

Update all tracked Python scripts in a repository (pre-commit passes every
matching file to the hook):

```bash
pre-commit run uv-pep723-upgrade --all-files --hook-stage manual
```

Or run on selected files:

```bash
pre-commit run uv-pep723-upgrade --hook-stage manual --files script.py
```

The command-line tool can also scan a directory tree itself (this cannot be
combined with file arguments, so it is not used by the hook):

```bash
uv-pep723-upgrade --all
```

## Behavior

For each script containing:

```python
# /// script
# dependencies = [
#     "requests",
# ]
# ///
```

the hook runs:

```bash
uv add --script --upgrade script.py requests
```

Only files with a `# /// script` metadata block are modified; blocks of other
types (or a bare `# ///`) are ignored.

Exit codes: `0` nothing changed, `1` at least one file was upgraded, `2` a
usage error, invalid metadata (e.g. more than one `script` block) or a failed
`uv` call. Every file is processed even if an earlier one changed or failed.
