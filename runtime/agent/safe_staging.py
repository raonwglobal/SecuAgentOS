"""Bounded tar extraction with safe paths and a sealed, read-only package tree."""
from __future__ import annotations
import os
import shutil
import tarfile
from pathlib import Path, PurePosixPath


def safe_extract_tar(archive_path, destination, *, max_files=2048,
                     max_total_bytes=536870912, max_file_bytes=134217728,
                     seal_root=True):
    """Extract regular files/directories only and seal payload permissions.

    When seal_root is false, only the extraction root remains owner-writable
    for an atomic directory rename. Descendants are still sealed; the caller
    must seal the root immediately after promotion.
    """
    target = Path(destination)
    if target.exists():
        raise ValueError("staging_destination_exists")
    target.mkdir(parents=True, mode=0o700)
    root = target.resolve()
    try:
        with tarfile.open(archive_path, mode="r:*") as tar:
            members = tar.getmembers()
            if len(members) > max_files:
                raise ValueError("archive_file_limit_exceeded")
            total = 0
            validated = []
            for member in members:
                rel = PurePosixPath(member.name)
                if rel.is_absolute() or not rel.parts or any(
                    part in ("", ".", "..") for part in rel.parts
                ):
                    raise ValueError("archive_path_rejected")
                if not (member.isdir() or member.isfile()):
                    raise ValueError("archive_entry_type_rejected")
                if member.isfile():
                    if member.size < 0 or member.size > max_file_bytes:
                        raise ValueError("archive_file_size_exceeded")
                    total += member.size
                    if total > max_total_bytes:
                        raise ValueError("archive_total_size_exceeded")
                output = root.joinpath(*rel.parts)
                if os.path.commonpath((str(root), str(output.resolve(strict=False)))) != str(root):
                    raise ValueError("archive_path_rejected")
                validated.append((member, output))
            for member, output in validated:
                if member.isdir():
                    output.mkdir(parents=True, exist_ok=True, mode=0o700)
                    continue
                output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    source = tar.extractfile(member)
                    if source is None:
                        raise ValueError("archive_file_unreadable")
                    with source, os.fdopen(fd, "wb") as destination_stream:
                        fd = -1
                        remaining = member.size
                        while remaining:
                            chunk = source.read(min(1048576, remaining))
                            if not chunk:
                                raise ValueError("archive_truncated")
                            destination_stream.write(chunk)
                            remaining -= len(chunk)
                finally:
                    if fd >= 0:
                        os.close(fd)
                os.chmod(output, 0o555 if (member.mode & 0o111) else 0o444)
        for current, directories, _files in os.walk(root, topdown=False):
            for directory in directories:
                os.chmod(Path(current) / directory, 0o555)
            if seal_root or Path(current) != root:
                os.chmod(Path(current), 0o555)
        return target
    except Exception:
        try:
            target.chmod(0o700)
        except OSError:
            pass
        shutil.rmtree(target, ignore_errors=True)
        raise
