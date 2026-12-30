from __future__ import annotations

from typing import Any

import pytest
from tests.conftest import env_chars_data_mod


def _make_envcharsdata(**kwargs: Any):
    kwargs.setdefault("normal_quote", "")
    return env_chars_data_mod.EnvCharsData(**kwargs)


class TestEnvCharsDataAttributes:
    @pytest.mark.parametrize(
        "hard_quote,normal_quote,expected_all_quotes,expected_len",
        [
            ("'", '"', "'\"", 2),
            ("", "", "", 0),
            ("'", "", "'", 1),
            ("", '"', '"', 1),
        ],
    )
    def test_all_quotes_combinations(
        self,
        hard_quote: str,
        normal_quote: str,
        expected_all_quotes: str,
        expected_len: int,
    ):
        info = _make_envcharsdata(hard_quote=hard_quote, normal_quote=normal_quote)
        assert info.all_quotes == expected_all_quotes
        assert info.all_quotes_len == expected_len


class TestEnvCharsDataConstructor:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("is_posix", True),
            ("expand", "$"),
            ("windup", ">"),
            ("escape", "\\"),
            ("cutter", "#"),
            ("hard_quote", "'"),
            ("normal_quote", '"'),
        ],
    )
    def test_constructor_all_fields(self, field: str, value: Any):
        info = _make_envcharsdata(**{field: value})
        assert getattr(info, field) == value

    def test_constructor_defaults(self):
        info = _make_envcharsdata()

        assert not info.is_posix
        assert info.expand == ""
        assert info.windup == ""
        assert info.escape == ""
        assert info.cutter == ""
        assert info.hard_quote == ""
        assert info.normal_quote == ""
        assert info.all_quotes == ""
        assert info.all_quotes_len == 0
        assert info.hard_quote_len == 0
        assert info.normal_quote_len == 0

    @pytest.mark.parametrize(
        "field,value,expected_len",
        [
            ("expand", "$", 1),
            ("windup", ">", 1),
            ("escape", "\\", 1),
            ("cutter", "#", 1),
            ("hard_quote", "'", 1),
            ("normal_quote", '"', 1),
        ],
    )
    def test_constructor_lengths_set(self, field: str, value: str, expected_len: int):
        info = _make_envcharsdata(**{field: value})
        assert getattr(info, f"{field}_len") == expected_len

    @pytest.mark.parametrize(
        "field",
        ["expand", "windup", "escape", "cutter", "hard_quote", "normal_quote"],
    )
    def test_constructor_lengths_zero_for_empty(self, field: str):
        info = _make_envcharsdata()
        assert getattr(info, f"{field}_len") == 0


class TestEnvCharsDataCopyWith:
    @pytest.mark.parametrize(
        "field,val1,val2",
        [
            ("is_posix", True, False),
            ("expand", "$", "%"),
            ("windup", "", ">"),
            ("escape", "\\", "^"),
            ("cutter", "#", "::"),
            ("hard_quote", "'", ""),
            ("normal_quote", '"', ""),
        ],
    )
    def test_copy_with_single_field_changed(self, field: str, val1: Any, val2: Any):
        src = _make_envcharsdata(**{field: val1})
        result = src.copy_with(**{field: val2})
        assert getattr(result, field) == val2

    def test_copy_with_no_changes(self):
        src = _make_envcharsdata(
            is_posix=True,
            expand="$",
            windup=">",
            escape="\\",
            cutter="#",
            hard_quote="'",
            normal_quote='"',
        )

        result = src.copy_with()

        assert result.is_posix
        assert result.expand == "$"
        assert result.windup == ">"
        assert result.escape == "\\"
        assert result.cutter == "#"
        assert result.hard_quote == "'"
        assert result.normal_quote == '"'

    def test_copy_with_multiple_changes(self):
        src = _make_envcharsdata(
            is_posix=True,
            expand="$",
            windup="",
            escape="\\",
            cutter="#",
            hard_quote="'",
            normal_quote='"',
        )

        result = src.copy_with(expand="%", windup=">", escape="^")

        assert result.is_posix
        assert result.expand == "%"
        assert result.windup == ">"
        assert result.escape == "^"
        assert result.cutter == "#"
        assert result.hard_quote == "'"
        assert result.normal_quote == '"'

    def test_copy_with_returns_new_object(self):
        src = _make_envcharsdata(expand="$")

        result = src.copy_with()

        assert result is not src

    def test_copy_with_none_value_overrides(self):
        src = _make_envcharsdata(expand="$")

        result = src.copy_with(expand=None)

        assert result.expand == "$"


class TestEnvCharsDataEquality:
    @pytest.mark.parametrize(
        "field,val1,val2",
        [
            ("is_posix", True, False),
            ("expand", "$", "%"),
            ("windup", "", ">"),
            ("escape", "\\", "^"),
            ("cutter", "#", "::"),
            ("hard_quote", "'", ""),
            ("normal_quote", '"', ""),
        ],
    )
    def test_eq_different_single_field(self, field: str, val1: Any, val2: Any):
        info1 = _make_envcharsdata(**{field: val1})
        info2 = _make_envcharsdata(**{field: val2})
        assert info1 != info2

    def test_eq_equal_objects(self):
        info1 = _make_envcharsdata(
            is_posix=True,
            expand="$",
            windup="",
            escape="\\",
            cutter="#",
            hard_quote="'",
            normal_quote='"',
        )
        info2 = _make_envcharsdata(
            is_posix=True,
            expand="$",
            windup="",
            escape="\\",
            cutter="#",
            hard_quote="'",
            normal_quote='"',
        )
        assert info1 == info2

    def test_eq_with_none(self):
        info = _make_envcharsdata(expand="$")
        assert info is not None

    def test_eq_with_different_type(self):
        info = _make_envcharsdata(expand="$")
        assert info != "not an EnvCharsData"
        assert info != 42
        assert info != {"expand": "$"}

    def test_eq_all_attributes_differ(self):
        info1 = _make_envcharsdata(
            is_posix=True,
            expand="$",
            windup="",
            escape="\\",
            cutter="#",
            hard_quote="'",
            normal_quote='"',
        )
        info2 = _make_envcharsdata(
            is_posix=False,
            expand="%",
            windup=">",
            escape="^",
            cutter="::",
            hard_quote="",
            normal_quote="",
        )
        assert info1 != info2

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"cmd_ops": "|"},
            {"cmd_ops": "|&"},
            {"cmd_ops": " |"},
        ],
    )
    def test_eq_with_different_cmd_ops(self, kwargs: dict[str, str]):
        info1 = _make_envcharsdata(expand="$")
        info2 = _make_envcharsdata(expand="$", **kwargs)
        assert info1 != info2


class TestEnvCharsDataCmdOps:
    @pytest.mark.parametrize(
        "cmd_ops,pat_substr",
        [
            (None, "\\s+"),
            (" ", "\\s+"),
            ("|", "\\|+"),
            ("&", "\\&+"),
            (";", ";+"),
        ],
    )
    def test_cmd_ops_re_pattern(self, cmd_ops: str | None, pat_substr: str):
        info = _make_envcharsdata(expand="$", cmd_ops=cmd_ops)
        inner = info.cmd_ops_re.pattern
        assert pat_substr in inner


class TestEnvCharsDataSplitGlued:
    @pytest.mark.parametrize(
        "input_str,cmd_ops,expected",
        [
            (None, None, []),
            ("", None, []),
            ("hello", None, ["hello"]),
            ("a  b", None, ["a", "  ", "b"]),
            ("   ", None, ["   "]),
            ("2>&1", None, ["2>&1"]),
            ("2>1", None, ["2>1"]),
            ("a|b", "|", ["a", "|", "b"]),
            ("a|b|c", "|", ["a", "|", "b", "|", "c"]),
            ("a&b", "&", ["a", "&", "b"]),
            ("a&&b", "&", ["a", "&&", "b"]),
            ("2>&1", ">&", ["2>&1"]),
            ("a>&b", ">&", ["a", ">&", "b"]),
            ("a<&b", "<&", ["a", "<&", "b"]),
            ("a>&b", "&", ["a>", "&", "b"]),
            ("2>&1", "&", ["2>", "&1"]),
        ],
    )
    def test_split_glued(
        self,
        input_str: str | None,
        cmd_ops: str | None,
        expected: list[str],
    ):
        info = _make_envcharsdata(expand="$", cmd_ops=cmd_ops)
        result = info.split_glued(input_str)
        assert result == expected
