###############################################################################
# envara (C) Alexander Iurovetski 2026
#
# A class to read series of key=value lines from a text file, remove line
# comments, expand environment values and arguments, expand escaped characters
# and set or update those as environment variables
#
# It also allows hierarchical OS-specific stacking of such files, as for
# instance, locations and filenames of executables like Google Chrome are
# quite specific to Linux, macOS and Windows. As a result, it is possible
# confine OS-specific things to such files making the application portable
#
###############################################################################

from __future__ import annotations

import os
from pathlib import Path
import pathlib
import re
from typing import ClassVar, Final

from envara.env_chars import EnvChars, EnvCharsData
from envara.env_file_flags import EnvFileFlags
from envara.env_filter import EnvFilter
from envara.env import Env
from envara.env_expand_flags import EnvExpandFlags
from envara.env_filters import EnvFilters
from envara.env_platform_flags import EnvPlatformFlags

###############################################################################
# Implementation
###############################################################################


class EnvFile:
    DEFAULT_EXPAND_FLAGS: ClassVar[EnvExpandFlags] = (
        EnvExpandFlags.DEFAULT | EnvExpandFlags.STRIP_COMMENT
    )
    """Default flags to expand environment variables at every line in the file"""

    DEFAULT_SUFFIX: ClassVar[str] = ".env"
    """Default file type (filename extension)"""

    EOF_CHAR: ClassVar[str] = "\x1a"
    """End-of-file character (`\\x1A`) used to delimit adjacent files in concatenated content"""

    RE_KEY_VALUE: ClassVar[re.Pattern[str]] = re.compile(r"\s*=\s*")
    """Regex to split a string into key and value"""

    __loaded: list[str] = []
    """Internal list of files that were loaded already"""

    ###########################################################################

    @staticmethod
    def get_files(
        dir: Path | None = None,
        indicator: str | None = None,
        flags: EnvFileFlags = EnvFileFlags.ADD_PLATFORMS_BEFORE,
        *filters: list[EnvFilter] | EnvFilter | None,
    ) -> list[Path]:
        """
        Get a list of eligible files. Adds a list of platform names if
        `EnvFileFlags.ADD_PLATFORMS_BEFORE` is set in `flags` (default).

        :param dir: Directory to look in.
        :type dir: `Path` | `None`

        :param indicator: Necessary part of every relevant filename.
        :type indicator: `str`

        :param flags: Controls platform name insertion into filters.
        :type flags: `EnvFileFlags` (default: `EnvFileFlags.ADD_PLATFORMS_BEFORE`)

        :param filters: One or more `EnvFilter` objects showing what the
            current value(s) and all possibilities are; should be matched
            against: `EnvFile.get_files(EnvFilter(cur_values='prod*',
            all_values=['dev', 'test', 'prod', 'production']), EnvFilter(
            cur_values=['jp', 'en'], all_values='en,fr,de,jp'))`
        :type filters: `*EnvFilter`

        :return: List of matching paths in the given directory.
        :rtype: `list[Path]`
        """

        # Adjust arguments

        dir = dir or pathlib.Path()

        # Define extended filters as a growable list that is initially empty

        filters_ex: list[EnvFilter] = []
        plat_flags = EnvPlatformFlags.NONE

        # Add the platforms filter before the other ones (if required)

        if flags & EnvFileFlags.ADD_PLATFORMS_BEFORE:
            filters_ex.append(
                EnvFilter(
                    indicator,
                    cur_values=Env.get_cur_platforms(plat_flags),
                    all_values=Env.get_all_platforms(plat_flags),
                )
            )

        # Append the filters passed as separate arguments

        if filters:
            for filter in filters:
                if isinstance(filter, list):
                    filters_ex.extend(filter)
                elif filter:
                    filters_ex.append(filter)

        # Add the platforms filter  after the other ones (if required)

        if flags & EnvFileFlags.ADD_PLATFORMS_AFTER:
            filters_ex.append(
                EnvFilter(
                    indicator,
                    cur_values=Env.get_cur_platforms(plat_flags),
                    all_values=Env.get_all_platforms(plat_flags),
                )
            )

        # Fallback: append a minimal set of filters if no other filter
        # already added

        if len(filters_ex) <= 0:
            filters_ex.append(EnvFilter())

        # Grab filenames of all files in the given directory

        file_names = [entry.name for entry in dir.iterdir() if entry.is_file()]

        # Filter and sort filenames

        file_names = EnvFilters.process(file_names, filters_ex)

        # Return paths to the files filtered and sorted above

        return [dir / file_name for file_name in file_names]

    ###########################################################################

    @staticmethod
    def load(
        dir: Path | None = None,
        indicator: str = EnvFilter.DEFAULT_INDICATOR,
        file_flags: EnvFileFlags = EnvFileFlags.ADD_PLATFORMS_BEFORE,
        args: list[str] | None = None,
        expand_flags: EnvExpandFlags = DEFAULT_EXPAND_FLAGS,
        *filters: list[EnvFilter] | EnvFilter,
    ):
        """
        Add key-expanded-value pairs from `.env`-compliant file(s) to `os.environ`.

        :param dir: Default directory to locate platform-specific files.
        :type dir: `Path` | `None`

        :param indicator: Necessary part of every relevant filename
            (default: `EnvFilter.DEFAULT_INDICATOR`).
        :type indicator: `str`

        :param file_flags: Describes what and how to load.
        :type file_flags: `EnvFileFlags`

        :param args: List of arguments (e.g. application args) to expand
            placeholders like `$1`, `${2}`, etc.
        :type args: `list[str]` | `None`

        :param expand_flags: Describes how to expand env vars and app args.
        :type expand_flags: `EnvExpandFlags`

        :param filters: One or more `EnvFilter` objects showing what the
            current value(s) and all possibilities are; should be matched
            against: `EnvFile.get_files(EnvFilter(cur_values='prod*',
            all_values=['dev', 'test', 'prod', 'production']), EnvFilter(
            cur_values=['jp', 'en'], all_values='en,fr,de,jp'))`
        :type filters: `*EnvFilter`

        """

        files: list[Path] = EnvFile.get_files(dir, indicator, file_flags, *filters)
        content: str = EnvFile.read_text(files, file_flags)

        EnvFile.load_from_str(content, args=args, expand_flags=expand_flags)

    ###########################################################################

    @staticmethod
    def load_from_str(
        data: str | None,
        args: list[str] | None = None,
        expand_flags: EnvExpandFlags = DEFAULT_EXPAND_FLAGS,
    ):
        """
        Add key-expanded-value pairs from a string buffer to `os.environ`.

        :param data: String to parse, then load env variables from.
        :type data: `str` | `None`

        :param args: List of arguments (e.g. application args) to expand
            placeholders like `$1`, `${2}`, etc.
        :type args: `list[str]` | `None`

        :param expand_flags: Describes how to expand env vars and app args.
        :type expand_flags: `EnvExpandFlags`
        """

        # Split data into lines and loop through every line

        environ = os.environ

        if data is None:
            return

        chars = EnvChars.Current
        is_eof = True

        for line in data.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            # Remove all leading and trailing whitespaces

            line = line.strip()

            # Skip an empty line

            if not line:
                continue

            # Acknowledge beginning of the next file

            if line[0] == EnvFile.EOF_CHAR:
                is_eof = True
                continue

            # If the first line in a file starts with any of the known
            # cutters, switch EnvCharsData

            if is_eof:
                is_eof = False
                chars, is_found = EnvFile.select_chars(line, chars)
                if is_found:
                    continue

            # Break into key and value and skip if can't do that

            parts = EnvFile.RE_KEY_VALUE.split(line, maxsplit=1)

            if len(parts) < 2:
                continue

            key, val = parts

            if not key:
                continue

            # Expand the value and add to the dict of environment variables

            if val:
                expanded = Env.expand(val, args=args, flags=expand_flags, chars=chars)
                environ[key] = str(expanded)
            elif key in environ:
                del environ[key]

    ###########################################################################

    @staticmethod
    def read_text(
        files: list[Path], flags: EnvFileFlags = EnvFileFlags.ADD_PLATFORMS_BEFORE
    ) -> str:
        """
        Load the content of all files as text and return. May
        discard previously loaded content if the `EnvFileFlags.RESET_ACCUMULATED`
        flag is set.

        :param files: List of `Path` objects to read text from.
        :type files: `list[Path]`

        :param flags: Describes what and how to load.
        :type flags: `EnvFileFlags`
        """

        # Initialise the content

        result: list[str] = []

        # If required, discard information about the files already loaded

        if flags & EnvFileFlags.RESET_ACCUMULATED:
            EnvFile.__loaded = []

        # Accumulate the content

        for file in files:
            file_str = str(file)

            # If the file of that path was loaded already, skip it

            if file_str in EnvFile.__loaded:
                continue

            # Avoid multiple loads of the same file

            EnvFile.__loaded.append(file_str)

            # Read the file content ignoring any issue

            try:
                if result:
                    result.append(EnvFile.EOF_CHAR)
                result.append(file.read_text())
            except Exception:
                pass

        # Return the content

        return "\n".join(result)

    ###########################################################################

    @staticmethod
    def select_chars(
        input: str | None, chars: EnvCharsData = EnvChars.Current
    ) -> tuple[EnvCharsData, bool]:
        """
        Choose new environment-specific chars based on `input` starting with
        one of the known cutters (line comment starters).

        :param input: Input string to inspect.
        :type input: `str` | `None`

        :param chars: Currently selected chars.
        :type chars: `EnvCharsData`

        :return: Chars to use and a boolean (`True` if the input starts with
            a cutter).
        :rtype: `tuple[EnvCharsData, bool]`
        """
        if not input:
            return chars, True

        inp = input.lstrip()

        if not inp or (chars.cutter and inp.startswith(chars.cutter)):
            return chars, True

        if inp.startswith(EnvChars.POSIX.cutter):
            return EnvChars.POSIX, True

        if inp.startswith(EnvChars.VMS.cutter):
            return EnvChars.VMS, True

        if inp.startswith(EnvChars.WINDOWS.cutter):
            return EnvChars.WINDOWS, True

        return chars, False


###############################################################################
