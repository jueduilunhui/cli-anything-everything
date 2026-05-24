"""cli-anything-everything — Agent-native CLI for Everything file search.

Wraps Everything's es.exe with JSON output, UTF-8 encoding,
REPL mode, and WSL/Windows dual-environment support.
"""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import click

VERSION = "1.0.0"

# ---- es.exe discovery ----
def _find_es() -> str | None:
    """Find es.exe on the system."""
    candidates = [
        r"E:\Tool\Everything\es.exe",
        r"C:\Program Files\Everything\es.exe",
        r"C:\Program Files (x86)\Everything\es.exe",
    ]
    for p in candidates:
        wsl_path = _win_to_wsl(p)
        if wsl_path and os.path.exists(wsl_path):
            return p  # return Windows path, subprocess handles it
    return None


def _win_to_wsl(win_path: str) -> str:
    """Convert Windows path to WSL path."""
    if not win_path or len(win_path) < 2:
        return ""
    drive = win_path[0].lower()
    rest = win_path[2:].replace("\\", "/").lstrip("/")
    return f"/mnt/{drive}/{rest}"


def _run_es(args: list[str]) -> str:
    """Run es.exe and return stdout as string (handles GBK encoding)."""
    win_path = _find_es()
    if not win_path:
        raise click.ClickException(
            "es.exe not found. Install Everything from https://www.voidtools.com/"
        )
    wsl_path = _win_to_wsl(win_path)
    
    result = subprocess.run(
        [wsl_path] + args, capture_output=True, timeout=30
    )
    # es.exe outputs GBK on Chinese Windows
    for encoding in ("utf-8", "gbk", "gb2312"):
        try:
            return result.stdout.decode(encoding)
        except UnicodeDecodeError:
            continue
    return result.stdout.decode("gbk", errors="replace")


def _parse_csv(text: str) -> list[dict[str, str]]:
    """Parse es.exe CSV output into list of dicts."""
    if not text.strip():
        return []
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def _normalize_row(row: dict[str, str]) -> dict[str, Any]:
    """Normalize a CSV row: strip keys, convert size to int."""
    out = {}
    for k, v in row.items():
        key = k.strip().lower().replace(" ", "_")
        if key == "size" and v:
            try:
                out[key] = int(v.replace(",", ""))
            except ValueError:
                out[key] = v
        elif key in ("date_modified", "date_created", "date_accessed"):
            out[key] = v
        else:
            out[key] = v
    return out


# ---- Click CLI ----
@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.pass_context
def cli(ctx: click.Context, as_json: bool) -> None:
    """Agent-native CLI for Everything file search."""
    ctx.ensure_object(dict)
    ctx.obj["as_json"] = as_json


@cli.command()
@click.argument("query", required=False, default="")
@click.option("-n", "--max-results", type=int, default=50, help="Max results.")
@click.option("-o", "--offset", type=int, default=0, help="Zero-based offset.")
@click.option("--regex", is_flag=True, help="Use regex search.")
@click.option("--case", "case_sensitive", is_flag=True, help="Case-sensitive.")
@click.option("--whole-word", is_flag=True, help="Match whole words.")
@click.option("--match-path", is_flag=True, help="Match full path.")
@click.option("--sort-by", default="name", help="Sort column (name, path, size, date-modified, etc.)")
@click.option("--ascending", is_flag=True, help="Sort ascending.")
@click.option("--after", "date_after", help="Filter: modified after YYYY-MM-DD.")
@click.option("--before", "date_before", help="Filter: modified before YYYY-MM-DD.")
@click.option("--ext", "ext_filter", help="Filter by extension (e.g. .pdf, .xlsx).")
@click.pass_context
def search(
    ctx: click.Context,
    query: str,
    max_results: int,
    offset: int,
    regex: bool,
    case_sensitive: bool,
    whole_word: bool,
    match_path: bool,
    sort_by: str,
    ascending: bool,
    date_after: str | None,
    date_before: str | None,
    ext_filter: str | None,
) -> None:
    """Search files using Everything.

    \b
    Examples:
      cli-anything-everything search "*.pdf"
      cli-anything-everything search "report" --ext .xlsx --after 2026-05-01
      cli-anything-everything --json search "budget" -n 20
    """
    as_json = ctx.obj["as_json"]

    # Build es.exe arguments
    build_query = query
    if ext_filter:
        build_query = f"{build_query} ext:{ext_filter.lstrip('.')}"
    if date_after:
        build_query = f"{build_query} dm:>={date_after}"
    if date_before:
        build_query = f"{build_query} dm:<={date_before}"

    # Column order: filename, path, size, date-modified, date-created
    args = [
        "-csv",
        "-n", str(max_results),
        "-o", str(offset),
        "-filename-column",
        "-path-column",
        "-size",
        "-date-modified",
        "-date-created",
    ]

    if regex:
        args.append("-regex")
    if case_sensitive:
        args.append("-case")
    if whole_word:
        args.append("-whole-word")
    if match_path:
        args.append("-match-path")

    # Sort
    sort_map = {
        "name": "name", "path": "path", "size": "size",
        "date-modified": "date-modified", "date-created": "date-created",
        "extension": "extension",
    }
    es_sort = sort_map.get(sort_by.lower(), "name")
    dir_suffix = "-ascending" if ascending else "-descending"
    args.extend(["-sort", es_sort + dir_suffix])

    args.append(build_query.strip())

    try:
        raw = _run_es(args)
    except click.ClickException as e:
        if as_json:
            click.echo(json.dumps({"error": str(e), "results": []}, ensure_ascii=False))
        else:
            click.echo(f"Error: {e}", err=True)
        return

    # Parse CSV
    rows = _parse_csv(raw)
    results = [_normalize_row(r) for r in rows]

    if as_json:
        click.echo(json.dumps({"query": build_query.strip(), "count": len(results), "results": results}, ensure_ascii=False, indent=2))
    else:
        if not results:
            click.echo("No results found.")
            return
        # Table output
        click.echo(f"\nFound {len(results)} results for: {build_query.strip()}\n")
        for i, r in enumerate(results):
            fullpath = r.get("filename", r.get("name", "?"))
            name = os.path.basename(fullpath) if fullpath != "?" else "?"
            path = r.get("path", "?")
            size = r.get("size", "?")
            if isinstance(size, int):
                size = _fmt_size(size)
            dm = r.get("date_modified", "?")
            click.echo(f"{i+1:4}. {name}")
            click.echo(f"      {fullpath}")
            click.echo(f"      {size}  |  {dm}")
            click.echo()


def _fmt_size(size_bytes: int) -> str:
    """Format bytes to human-readable."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.0f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.0f} PB"


# ---- REPL ----
@cli.command(name="shell")
@click.pass_context
def repl(ctx: click.Context) -> None:
    """Start interactive REPL for Everything search."""
    try:
        from prompt_toolkit import PromptSession
    except ImportError:
        click.echo("REPL requires prompt-toolkit. Install: pip install prompt-toolkit")
        return

    as_json = ctx.obj["as_json"]
    session = PromptSession()

    click.echo(f"Everything CLI REPL v{VERSION}")
    click.echo('Type "help" for commands, "exit" to quit.\n')

    while True:
        try:
            line = session.prompt("everything> ").strip()
        except (EOFError, KeyboardInterrupt):
            click.echo("\nBye!")
            break

        if not line:
            continue
        if line.lower() in ("exit", "quit", "q"):
            click.echo("Bye!")
            break
        if line.lower() == "help":
            click.echo("Commands: search <query>, exit, help")
            click.echo("Search syntax: https://www.voidtools.com/support/everything/searching/")
            continue

        # Treat as search query
        try:
            raw = _run_es([
                "-csv", "-n", "50",
                "-filename-column", "-path-column", "-size", "-date-modified", "-date-created",
                line
            ])
        except click.ClickException as e:
            click.echo(f"Error: {e}", err=True)
            continue

        rows = _parse_csv(raw)
        results = [_normalize_row(r) for r in rows]

        if as_json:
            click.echo(json.dumps({"query": line, "count": len(results), "results": results}, ensure_ascii=False, indent=2))
        else:
            for i, r in enumerate(results, 1):
                fullpath = r.get("filename", r.get("name", "?"))
                name = os.path.basename(fullpath) if fullpath != "?" else "?"
                size = r.get("size", "?")
                if isinstance(size, int):
                    size = _fmt_size(size)
                click.echo(f"{i:3}. {name}")
                click.echo(f"     {fullpath}")
                click.echo(f"     {size}  |  {r.get('date_modified', '?')}")


@cli.command()
def version() -> None:
    """Show version."""
    click.echo(f"cli-anything-everything v{VERSION}")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
