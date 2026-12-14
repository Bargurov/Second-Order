"""Local storage for one operator's private intake window.

Each numbered file binds the exact previous file and is created exclusively.
The separate head detects a lost tail. An interrupted append leaves either a
complete chain or evidence of the interruption. Never repair it on read or
silently start over. Keep an independent tip to detect whole-vault rollback.
The operator controls the directory and its ancestors throughout each call.
"""

import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat


_REPO = Path(__file__).resolve().parents[1]
_HEAD = "intake.head"
_START = "intake-v1"


class VaultError(ValueError):
    """The vault or the proposed append could not be verified."""


@contextmanager
def _private_errors():
    try:
        yield
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        raise VaultError("Intake vault unavailable or inconsistent.") from None


def _plain(path: Path, *, directory: bool) -> None:
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError


def _location(root: Path) -> Path:
    if not isinstance(root, Path):
        raise ValueError
    path = root.absolute()
    if path.is_relative_to(_REPO) or path.drive.startswith("\\\\"):
        raise ValueError
    for part in path.parts[1:]:
        if part.casefold() in ("..", ".git", ".claude") or part.endswith((" ", ".")) or ":" in part:
            raise ValueError
    for component in [*reversed(path.parents), path]:
        try:
            _plain(component, directory=True)
        except FileNotFoundError:
            break
        if os.path.lexists(component / ".git") or (component != path and os.path.lexists(component / _HEAD)):
            raise ValueError
    # Resolve Windows short-name aliases only after ruling out links.
    resolved = path.resolve()
    if resolved.is_relative_to(_REPO) or any(p.casefold() in (".git", ".claude") for p in resolved.parts):
        raise ValueError
    return path


def _canonical(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _envelope(index: int, previous: str, record: dict, raw: bytes, text: str) -> bytes:
    if type(record) is not dict or type(raw) is not bytes or type(text) is not str:
        raise ValueError
    return (
        _canonical(
            {
                "index": index,
                "previous": previous,
                "record": record,
                "raw": base64.b64encode(raw).decode("ascii"),
                "text": text,
            }
        )
        + b"\n"
    )


def _load(path: Path) -> tuple[list[tuple[dict, bytes, str]], str, set[bytes]]:
    try:
        files = {entry.name for entry in path.iterdir()}
    except FileNotFoundError:
        files = set()
    rows, previous, seen = [], _START, set()
    if not files:
        return rows, previous, seen
    names = [f"{i:08d}.json" for i in range(1, len(files))]
    if not names or files != {_HEAD, *names}:
        raise ValueError
    for name in files:
        _plain(path / name, directory=False)
    for index, name in enumerate(names, 1):
        data = (path / name).read_bytes()
        value = json.loads(data.decode("utf-8"))
        record, raw, text = value["record"], base64.b64decode(value["raw"], validate=True), value["text"]
        # Exact re-encoding also refuses duplicate keys, extra fields and trailing data.
        if data != _envelope(index, previous, record, raw, text):
            raise ValueError
        key = _canonical(record)
        if key in seen:
            raise ValueError
        seen.add(key)
        rows.append((record, raw, text))
        previous = hashlib.sha256(data).hexdigest()
    if (path / _HEAD).read_bytes() != (previous + "\n").encode():
        raise ValueError
    return rows, previous, seen


def validate_root(root: Path) -> None:
    """Require a dedicated directory outside source control, with no links."""
    read(root)


def read(root: Path) -> list[tuple[dict, bytes, str]]:
    """Verify the entire window before returning any records. Never create files."""
    with _private_errors():
        return _load(_location(root))[0]


def _create(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def _sync_directory(path: Path) -> None:
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def append(root: Path, record: dict, raw: bytes, text: str, *, expected_count: int | None = None) -> str:
    """Append once, optionally conditional on a previous read, and return the new SHA-256 tip."""
    with _private_errors():
        path = _location(root)
        rows, previous, seen = _load(path)
        if expected_count is not None and expected_count != len(rows):
            raise ValueError
        index = len(rows) + 1
        data = _envelope(index, previous, record, raw, text)
        if json.loads(data)["record"] != record or _canonical(record) in seen:
            raise ValueError
        tip = hashlib.sha256(data).hexdigest()
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Only one writer can reserve this index. While the head lags, any
        # later reader or writer refuses the incomplete chain.
        _create(path / f"{index:08d}.json", data)
        pending = path / "intake.pending"
        _create(pending, (tip + "\n").encode())
        _sync_directory(path)
        os.replace(pending, path / _HEAD)
        _sync_directory(path)
        return tip
