---
name: cli-anything-everything
description: >-
  Agent-native CLI for Everything file search on Windows.
  Wraps es.exe with JSON output, UTF-8 encoding, REPL mode,
  and WSL/Linux dual-environment support.
---

# cli-anything-everything

CLI harness for [Everything](https://www.voidtools.com) file search — built with the CLI-Anything pattern.
Uses Everything's `es.exe` command-line interface under the hood, adding agent-friendly JSON output,
GBK→UTF-8 encoding, and interactive REPL mode.

## Requirements

- [Everything](https://www.voidtools.com) must be installed and running
- es.exe must be in a standard install location (autodetected)

## Installation

```bash
pip install cli-anything-everything
```

## Usage

```bash
# Search files
cli-anything-everything search "*.pdf" -n 20

# JSON output (for AI agents)
cli-anything-everything --json search "report" --ext xlsx --after 2026-05-01

# Interactive REPL
cli-anything-everything shell
```

## Command Reference

| Command | Description |
|---------|-------------|
| `search <query>` | Search files with Everything syntax |
| `shell` | Interactive REPL mode |
| `version` | Show version |

### Search Options

| Flag | Description |
|------|-------------|
| `-n, --max-results` | Max results (default: 50) |
| `-o, --offset` | Zero-based offset |
| `--regex` | Use regex search |
| `--case` | Case-sensitive |
| `--whole-word` | Match whole words |
| `--match-path` | Match full path |
| `--sort-by` | Sort column (name, path, size, date-modified) |
| `--ascending` | Sort ascending |
| `--after` | Filter: modified after YYYY-MM-DD |
| `--before` | Filter: modified before YYYY-MM-DD |
| `--ext` | Filter by extension |
| `--json` | Output as JSON |

## For AI Agents

- Always use `--json` flag for structured output
- Everything only indexes Windows file systems (not WSL `/home/`)
- es.exe outputs GBK on Chinese Windows — the CLI auto-converts to UTF-8
- From WSL, ensure `binfmt_misc` WSLInterop is registered
- Date filters (`--after`/`--before`) are applied via Everything's `dm:` syntax
