"""The app's own files, under one folder (design, Section 8.5): ``segments/<id>/<file>``, each video as it came, and
``cases/<id>/``, the evidence copied from the detection service, which deletes its own after 7 days. The database
keeps paths relative to this folder, so that the folder can move."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import BinaryIO

CHUNK_BYTES = 1 << 20


class TooLarge(Exception):
    """The upload is larger than the limit."""


class EmptyUpload(Exception):
    """The upload has no bytes."""


def safe_name(filename: str) -> str:
    """A file name that stays in its folder: no folders, and only letters, digits, dots, dashes and underscores."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).lstrip(".")
    return name[-120:] or "video.mp4"


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, relative: str) -> Path:
        return self.root / relative

    @staticmethod
    def segment_video(segment_id: int, filename: str) -> str:
        return f"segments/{segment_id}/{safe_name(filename)}"

    @staticmethod
    def case_file(case_id: int, name: str) -> str:
        return f"cases/{case_id}/{name}"

    def save(self, source: BinaryIO, relative: str, max_bytes: int) -> int:
        """Copies ``source`` to ``relative`` in pieces, and returns its size. Over ``max_bytes``, or empty, nothing is kept."""
        path = self.path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        try:
            with path.open("wb") as out:
                while chunk := source.read(CHUNK_BYTES):
                    written += len(chunk)
                    if written > max_bytes:
                        raise TooLarge(f"larger than {max_bytes} bytes")
                    out.write(chunk)
            if written == 0:
                raise EmptyUpload("no bytes")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return written

    def delete_folder(self, relative: str) -> None:
        shutil.rmtree(self.path(relative), ignore_errors=True)
