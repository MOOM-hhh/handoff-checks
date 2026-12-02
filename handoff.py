"""Read-only checks for files you are about to hand off."""

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def zip_list(archive: Path, manifest: Path) -> Iterator[str]:
    with manifest.open(encoding="utf-8-sig") as stream:
        expected = {line.removesuffix("\n") for line in stream}
    expected.discard("")

    with ZipFile(archive) as bundle:
        actual = Counter(entry.filename for entry in bundle.infolist() if not entry.is_dir())

    for name in sorted(expected - actual.keys()):
        yield f"Missing from ZIP {name!r}."
    for name in sorted(actual.keys() - expected):
        yield f"Extra in ZIP {name!r}."
    for name, count in sorted(actual.items()):
        if count > 1:
            yield f"Duplicate entry {name!r} appears {count} times."


def excel_ids(path: Path, columns: list[str]) -> Iterator[str]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if not header:
            raise ValueError("The CSV needs a header row.")

        selected = []
        for name in dict.fromkeys(columns):
            if header.count(name) != 1:
                raise ValueError(f"The CSV must contain exactly one column named {name!r}.")
            selected.append(header.index(name))

        line = rows.line_num + 1
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"Line {line} has {len(row)} fields. Expected {len(header)}.")
            for column in selected:
                value = row[column].strip()
                digits = value.isascii() and value.isdecimal()
                if digits and len(value) > 1 and value.startswith("0"):
                    risk = "lose leading zeros"
                elif digits and len(value) > 15:
                    risk = "lose precision"
                elif re.fullmatch(r"[0-9]+[Ee][+-]?[0-9]+", value):
                    risk = "be converted to scientific notation"
                else:
                    continue
                yield f"Line {line}, column {column + 1} ({header[column]!r}) may {risk}."
            line = rows.line_num + 1


def missing(first: int, last: int) -> str:
    if first == last:
        return f"Missing number {first}."
    return f"Missing numbers {first}-{last}."


def file_gaps(folder: Path, pattern: str, first: int, last: int) -> Iterator[str]:
    if pattern.count("{}") != 1:
        raise ValueError("Use {} once in the filename pattern.")
    if not 0 <= first <= last:
        raise ValueError("The range needs 0 <= first <= last.")

    prefix, suffix = pattern.split("{}")
    filename = re.compile(rf"{re.escape(prefix)}([0-9]+){re.escape(suffix)}")
    numbers: dict[int, list[str]] = defaultdict(list)
    for entry in folder.iterdir():
        match = filename.fullmatch(entry.name)
        if match and entry.is_file():
            numbers[int(match[1])].append(entry.name)

    next_expected = first
    for number, names in sorted(numbers.items()):
        if len(names) > 1:
            files = ", ".join(repr(name) for name in sorted(names))
            yield f"Duplicate number {number} in {files}."
        if not first <= number <= last:
            yield f"Number {number} is outside {first}-{last}."
            continue
        if number > next_expected:
            yield missing(next_expected, number - 1)
        next_expected = number + 1
    if next_expected <= last:
        yield missing(next_expected, last)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    archive = commands.add_parser("zip-list", help="compare ZIP entries with a file list")
    archive.add_argument("archive", type=Path)
    archive.add_argument("manifest", type=Path, help="UTF-8 file with one expected path per line")

    excel = commands.add_parser("excel-ids", help="flag CSV identifiers that Excel may convert")
    excel.add_argument("csv_file", type=Path)
    excel.add_argument("columns", nargs="+", help="column names as written in the CSV header")

    gaps = commands.add_parser("file-gaps", help="find gaps and repeats in numbered filenames")
    gaps.add_argument("folder", type=Path)
    gaps.add_argument("pattern", help="filename with {} in place of the number")
    gaps.add_argument("first", type=int)
    gaps.add_argument("last", type=int)

    args = parser.parse_args()
    if args.command == "zip-list":
        findings = zip_list(args.archive, args.manifest)
    elif args.command == "excel-ids":
        findings = excel_ids(args.csv_file, args.columns)
    else:
        findings = file_gaps(args.folder, args.pattern, args.first, args.last)

    count = 0
    try:
        for count, finding in enumerate(findings, start=1):
            print(finding)
    except (OSError, ValueError, BadZipFile, NotImplementedError, csv.Error) as error:
        print(f"Check failed. {error}", file=sys.stderr)
        return 2

    print(f"Findings: {count}")
    return int(count > 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
