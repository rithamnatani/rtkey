from __future__ import annotations

import base64
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PACKAGE = "rtkey"
VERSION = "0.1.0"


def _dist_info_dir() -> str:
    return f"{PACKAGE}-{VERSION}.dist-info"


def _wheel_name() -> str:
    return f"{PACKAGE}-{VERSION}-py3-none-any.whl"


def _metadata_text() -> str:
    return "\n".join(
        [
            "Metadata-Version: 2.1",
            f"Name: {PACKAGE}",
            f"Version: {VERSION}",
            "Summary: Keyboard layout analyzer CLI",
            "",
        ]
    )


def _wheel_text() -> str:
    return "\n".join(
        [
            "Wheel-Version: 1.0",
            "Generator: custom-build-backend",
            "Root-Is-Purelib: true",
            "Tag: py3-none-any",
            "",
        ]
    )


def _entry_points_text() -> str:
    return "\n".join(
        [
            "[console_scripts]",
            "rtkey = rtkey.cli:main",
            "",
        ]
    )


def _iter_files() -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []
    for path in sorted((SRC / PACKAGE).rglob("*")):
        if path.is_file():
            relative = path.relative_to(SRC).as_posix()
            files.append((path, relative))
    return files


def _record_rows(staged: list[tuple[str, bytes]]) -> list[list[str]]:
    rows: list[list[str]] = []
    for relative, content in staged:
        digest = hashlib.sha256(content).digest()
        encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        rows.append([relative, f"sha256={encoded}", str(len(content))])
    rows.append([f"{_dist_info_dir()}/RECORD", "", ""])
    return rows


def _build(wheel_directory: str) -> str:
    wheel_directory_path = Path(wheel_directory)
    wheel_directory_path.mkdir(parents=True, exist_ok=True)
    wheel_name = _wheel_name()
    wheel_path = wheel_directory_path / wheel_name

    staged: list[tuple[str, bytes]] = []
    for source_path, relative in _iter_files():
        staged.append((relative, source_path.read_bytes()))

    dist_info = _dist_info_dir()
    staged.append((f"{dist_info}/METADATA", _metadata_text().encode("utf-8")))
    staged.append((f"{dist_info}/WHEEL", _wheel_text().encode("utf-8")))
    staged.append((f"{dist_info}/entry_points.txt", _entry_points_text().encode("utf-8")))

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerows(_record_rows(staged))
    staged.append((f"{dist_info}/RECORD", buffer.getvalue().encode("utf-8")))

    with ZipFile(wheel_path, "w", compression=ZIP_DEFLATED) as archive:
        for relative, content in staged:
            archive.writestr(relative, content)

    return wheel_name


def build_wheel(wheel_directory: str, config_settings=None, metadata_directory=None) -> str:
    return _build(wheel_directory)


def build_editable(wheel_directory: str, config_settings=None, metadata_directory=None) -> str:
    return _build(wheel_directory)


def get_requires_for_build_wheel(config_settings=None) -> list[str]:
    return []


def get_requires_for_build_editable(config_settings=None) -> list[str]:
    return []


def prepare_metadata_for_build_wheel(metadata_directory: str, config_settings=None) -> str:
    dist_info = Path(metadata_directory) / _dist_info_dir()
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(_metadata_text(), encoding="utf-8")
    (dist_info / "WHEEL").write_text(_wheel_text(), encoding="utf-8")
    (dist_info / "entry_points.txt").write_text(_entry_points_text(), encoding="utf-8")
    return dist_info.name


def prepare_metadata_for_build_editable(metadata_directory: str, config_settings=None) -> str:
    return prepare_metadata_for_build_wheel(metadata_directory, config_settings=config_settings)
