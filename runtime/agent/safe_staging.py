"""Bounded tar extraction with safe paths and a sealed, read-only package tree."""
from __future__ import annotations
import os, shutil, tarfile
from pathlib import Path, PurePosixPath

def safe_extract_tar(archive_path,destination,*,max_files=2048,max_total_bytes=536870912,max_file_bytes=134217728):
    target=Path(destination)
    if target.exists(): raise ValueError("staging_destination_exists")
    target.mkdir(parents=True,mode=0o700)
    root=target.resolve()
    try:
        with tarfile.open(archive_path,mode="r:*") as tar:
            members=tar.getmembers()
            if len(members)>max_files: raise ValueError("archive_file_limit_exceeded")
            total=0; validated=[]
            for m in members:
                rel=PurePosixPath(m.name)
                if rel.is_absolute() or not rel.parts or any(p in ("",".","..") for p in rel.parts): raise ValueError("archive_path_rejected")
                if not (m.isdir() or m.isfile()): raise ValueError("archive_entry_type_rejected")
                if m.isfile():
                    if m.size<0 or m.size>max_file_bytes: raise ValueError("archive_file_size_exceeded")
                    total+=m.size
                    if total>max_total_bytes: raise ValueError("archive_total_size_exceeded")
                out=root.joinpath(*rel.parts)
                if os.path.commonpath((str(root),str(out.resolve(strict=False))))!=str(root): raise ValueError("archive_path_rejected")
                validated.append((m,out))
            for m,out in validated:
                if m.isdir(): out.mkdir(parents=True,exist_ok=True,mode=0o700); continue
                out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                try:
                    src=tar.extractfile(m)
                    if src is None: raise ValueError("archive_file_unreadable")
                    with src,os.fdopen(fd,"wb") as dst:
                        fd=-1; remaining=m.size
                        while remaining:
                            chunk=src.read(min(1048576,remaining))
                            if not chunk: raise ValueError("archive_truncated")
                            dst.write(chunk); remaining-=len(chunk)
                finally:
                    if fd>=0: os.close(fd)
                os.chmod(out, 0o555 if (m.mode & 0o111) else 0o444)
        # Package payloads must be readable by the per-run DynamicUser, but
        # never writable by the package process. Strip all write/special bits.
        for current, directories, files in os.walk(root, topdown=False):
            for directory in directories:
                os.chmod(Path(current) / directory, 0o555)
            os.chmod(Path(current), 0o555)
        return target
    except Exception:
        shutil.rmtree(target,ignore_errors=True)
        raise
