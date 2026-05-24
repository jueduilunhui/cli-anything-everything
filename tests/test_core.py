"""Unit tests for cli-anything-everything (no es.exe backend required)."""

import io
import json

import pytest
from click.testing import CliRunner

from cli_anything_everything.cli import (
    _fmt_size,
    _normalize_row,
    _parse_csv,
    _win_to_wsl,
    cli,
    VERSION,
)


class TestPathConversion:
    def test_win_to_wsl_c_drive(self):
        assert _win_to_wsl(r"C:\Windows\System32\cmd.exe") == "/mnt/c/Windows/System32/cmd.exe"

    def test_win_to_wsl_e_drive(self):
        assert _win_to_wsl(r"E:\Tool\Everything\es.exe") == "/mnt/e/Tool/Everything/es.exe"

    def test_win_to_wsl_y_drive(self):
        assert _win_to_wsl(r"Y:\影视\电影\test.mp4") == "/mnt/y/影视/电影/test.mp4"

    def test_win_to_wsl_empty(self):
        assert _win_to_wsl("") == ""

    def test_win_to_wsl_short(self):
        assert _win_to_wsl("C") == ""


class TestSizeFormatting:
    def test_bytes(self):
        assert _fmt_size(0) == "0 B"
        assert _fmt_size(512) == "512 B"

    def test_kb(self):
        assert _fmt_size(1024) == "1 KB"
        assert _fmt_size(1536) == "2 KB"

    def test_mb(self):
        assert _fmt_size(1048576) == "1 MB"
        assert _fmt_size(5242880) == "5 MB"

    def test_gb(self):
        assert _fmt_size(1073741824) == "1 GB"

    def test_tb(self):
        assert _fmt_size(1099511627776) == "1 TB"


class TestCSVParsing:
    def test_empty(self):
        assert _parse_csv("") == []
        assert _parse_csv("   ") == []

    def test_single_row(self):
        csv_text = 'Filename,Path,Size,Date Modified\n"C:\\test.xlsx","C:\\",123,2025/01/01 12:00'
        results = _parse_csv(csv_text)
        assert len(results) == 1
        assert results[0]["Filename"] == "C:\\test.xlsx"

    def test_multiple_rows(self):
        csv_text = (
            'Filename,Path,Size,Date Modified\r\n'
            '"C:\\a.txt","C:\\",100,2025/01/01\r\n'
            '"C:\\b.txt","C:\\",200,2025/02/01\r\n'
        )
        results = _parse_csv(csv_text)
        assert len(results) == 2
        assert results[1]["Filename"] == "C:\\b.txt"

    def test_gbk_chinese(self):
        text = 'Filename,Path,Size,Date Modified\r\n"C:\\测试文件.xlsx","C:\\",1024,2025/06/15 10:30\r\n'
        results = _parse_csv(text)
        assert len(results) == 1
        assert results[0]["Size"] == "1024"


class TestNormalizeRow:
    def test_basic_normalization(self):
        row = {"Filename": "C:\\test.xlsx", "Path": "C:\\", "Size": "1024", "Date Modified": "2025/01/01"}
        result = _normalize_row(row)
        assert result["filename"] == "C:\\test.xlsx"
        assert result["path"] == "C:\\"
        assert result["size"] == 1024
        assert result["date_modified"] == "2025/01/01"

    def test_size_with_comma(self):
        row = {"Filename": "x", "Path": "y", "Size": "1,024", "Date Modified": ""}
        result = _normalize_row(row)
        assert result["size"] == 1024

    def test_size_empty(self):
        row = {"Filename": "x", "Path": "y", "Size": "", "Date Modified": ""}
        result = _normalize_row(row)
        assert result["size"] == ""


class TestCLI:
    @pytest.fixture
    def runner(self):
        return CliRunner()

    def test_version(self, runner):
        result = runner.invoke(cli, ["version"])
        assert result.exit_code == 0
        assert VERSION in result.output

    def test_search_help(self, runner):
        result = runner.invoke(cli, ["search", "--help"])
        assert result.exit_code == 0
        assert "--json" in result.output
        assert "--max-results" in result.output
        assert "--after" in result.output
        assert "--ext" in result.output

    def test_shell_command_exists(self, runner):
        result = runner.invoke(cli, ["shell", "--help"])
        assert result.exit_code == 0

    def test_json_flag_passthrough(self, runner):
        result = runner.invoke(cli, ["--json", "search", "--help"])
        assert result.exit_code == 0
