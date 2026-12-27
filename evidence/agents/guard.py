"""Keep the login out of everything that stays on disk, and read an agent's files without following its links.

Finds the token as it is, and in Base64, hex and percent encoding. Any other
disguise (split, reversed, compressed, encrypted) escapes. So the token must be
revoked after the experiment, whatever a scan says.
"""
import base64
import os
import pathlib
import re
import shutil
import stat
import zlib

MARK = b"[redacted]"
BIGGEST = 64 * 1024 * 1024


def encoded(text):
    """Patterns for `text` inside Base64 (three alignments), hex and percent encoding."""
    out = []
    for shift in range(3):
        whole = base64.b64encode(b"\0" * shift + text)
        # Leave out characters that also depend on the neighbouring bytes.
        first = (shift * 8 + 5) // 6
        last = (shift + len(text)) * 8 // 6
        core = re.escape(whole[first:last])
        out.append(core.replace(rb"\+", rb"[+\-]").replace(b"/", b"[/_]"))
    out.append(b"(?i:" + text.hex().encode() + b")")
    out.append(b"(?i:" + b"".join(b"(?:%%%02x|%s)" % (c, re.escape(bytes([c]))) for c in text) + b")")
    return out


class Guard:
    def __init__(self, *secrets):
        # Every Anthropic credential starts like this, so a scan works without knowing the token.
        tail = rb"[A-Za-z0-9+/_=%\-]*"
        found = [rb"sk-ant-[A-Za-z0-9_\-]{8,}"]
        found += [p + tail for p in encoded(b"sk-ant-")[:4]]
        found.append(rb"(?i:%73%6b(?:%2d|-)%61%6e%74(?:%2d|-))" + tail)
        for s in secrets:
            if s and len(s) >= 12:
                found = [re.escape(s.encode())] + encoded(s.encode()) + found
        self.pattern = re.compile(b"|".join(b"(?:" + p + b")" for p in found))

    def finds(self, data):
        return bool(self.pattern.search(data.encode("utf-8", "surrogateescape") if isinstance(data, str) else data))

    def redact(self, data):
        if isinstance(data, str):
            return self.pattern.sub(MARK, data.encode("utf-8", "surrogateescape")).decode("utf-8", "replace")
        return self.pattern.sub(MARK, data)

    def search(self, folder, skip=()):
        """Relative paths below `folder` whose name, link target or content holds a credential."""
        folder = pathlib.Path(folder)
        out = []
        for path in walk(folder, skip):
            name = str(path.relative_to(folder))
            if self.finds(name) or (path.is_symlink() and self.finds(os.readlink(path))):
                out.append(self.redact(name))
            elif any(self.finds(part) for part in chunks(path)):
                out.append(name)
        return out


def walk(folder, skip=()):
    """Every file and link, never through a link. Opens folders that an agent has closed to us."""
    for place, folders, files in os.walk(folder, followlinks=False, onerror=stop):
        here = pathlib.Path(place)
        for name in list(folders):
            path = here / name
            if path.is_symlink():
                folders.remove(name)
                files.append(name)
            elif str(path.relative_to(folder)) in skip:
                folders.remove(name)
            else:
                os.chmod(path, stat.S_IRWXU)
        for name in files:
            if str((here / name).relative_to(folder)) not in skip:
                yield here / name


def stop(error):
    raise error


def chunks(path, size=8 * 1024 * 1024, overlap=4096):
    """The content in overlapping pieces. Git's loose objects are unpacked. Links, pipes and devices are not opened."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except PermissionError:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR, follow_symlinks=False) if not path.is_symlink() else None
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:  # a link, or a socket
        return
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            return
        loose = zlib.decompressobj() if re.fullmatch(r"[0-9a-f]{38}|[0-9a-f]{62}", path.name) else None
        before = b""
        while True:
            data = f.read(size)
            if not data:
                return
            if loose:
                try:
                    data = loose.decompress(data)
                except zlib.error:
                    loose = None
            yield before + data
            before = data[-overlap:]


def read(path):
    """An agent's file as text, or None. Never through a link, never without end."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            return None
        return f.read(BIGGEST).decode("utf-8", "replace")


def remove(folder):
    """Delete a folder that an agent may have made hard to delete."""
    folder = pathlib.Path(folder)
    if folder.is_symlink() or folder.is_file():
        folder.unlink()
    elif folder.exists():
        os.chmod(folder, stat.S_IRWXU)
        for place, folders, _ in os.walk(folder, followlinks=False):
            for name in folders:
                path = pathlib.Path(place) / name
                if not path.is_symlink():
                    os.chmod(path, stat.S_IRWXU)
        shutil.rmtree(folder)


def nested_repositories(tree):
    """Folders below `tree`, other than `tree` itself, that hold a .git."""
    tree = pathlib.Path(tree)
    out = []
    for place, folders, files in os.walk(tree, followlinks=False):
        here = pathlib.Path(place)
        if ".git" in folders + files and here != tree:
            out.append(str(here.relative_to(tree)))
        folders[:] = [f for f in folders if f != ".git" and not (here / f).is_symlink()]
    return sorted(out)
