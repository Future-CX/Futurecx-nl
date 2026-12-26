"""Synchronise tracked site files from the repository root over explicit FTPS."""

import ftplib
import hashlib
import io
import json
import os
from pathlib import Path
import ssl
import subprocess


ROOT = "/domains/futurecx.nl/public_html"
STATE = ".futurecx-deploy-state.json"
TEMP = ".futurecx-deploy-upload"
DIRECTORIES = {"assets", "content", "data", "functions", "linkedin", "models"}


class DeploymentFTP(ftplib.FTP_TLS):
    """Offer the authenticated control session on every FTPS data connection."""

    def ntransfercmd(self, cmd, rest=None):
        if not self._prot_p:
            raise RuntimeError("FTPS data protection is required")
        # FTP_TLS normally wraps the data socket without offering a session.
        # Start with FTP's raw socket so it is wrapped exactly once.
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        try:
            secured = self.context.wrap_socket(
                conn, server_hostname=self.host, session=self.sock.session
            )
        except Exception:
            conn.close()
            raise
        return secured, size


def public(name):
    if name == ".htaccess":
        return True
    parts = name.split("/")
    if any(not p or p.startswith(".") for p in parts) or any(c in name for c in "\r\n\\"):
        return False
    if len(parts) == 1:
        return name.endswith((".html", ".php")) or name in {"llms.txt", "robots.txt", "sitemap.xml"}
    return parts[0] in DIRECTORIES and not name.endswith((".map", ".drawio", ".md"))


def inventory():
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    result = {}
    for name in filter(public, files):
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular file: {name}")
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not {"index.html", ".htaccess", "assets/css/theme.min.css"} <= result.keys():
        raise ValueError("Incomplete checkout")
    return result


def replace(ftp, name, stream):
    # A failed transfer must leave the previous version available.
    ftp.storbinary("STOR " + TEMP, stream, blocksize=65536)
    ftp.rename(TEMP, name)


def read_state(ftp):
    data = io.BytesIO()
    try:
        ftp.retrbinary("RETR " + STATE, data.write)
    except ftplib.error_perm as error:
        if not str(error).startswith("550"):
            raise
        print("No readable manifest. Uploading the site without deleting files.")
        return {}
    state = json.loads(data.getvalue())
    if not isinstance(state, dict) or not all(public(name) for name in state):
        raise ValueError("Invalid deployment manifest")
    return state


def sync(ftp, current):
    ftp.cwd(ROOT)
    previous = read_state(ftp)
    changed = [name for name in current if current[name] != previous.get(name)]
    removed = sorted(previous.keys() - current.keys())
    print(f"{len(changed)} uploads, {len(removed)} deletions, {len(current) - len(changed)} unchanged", flush=True)
    if not changed and not removed:
        return

    def save(state):
        replace(ftp, STATE, io.BytesIO(json.dumps(state, sort_keys=True).encode()))

    # Protect temporary files first. Invalidate changed entries before upload.
    # Never claim ownership of a new path until the upload has succeeded.
    if ".htaccess" in changed:
        with open(".htaccess", "rb") as stream:
            replace(ftp, ".htaccess", stream)
        changed.remove(".htaccess")
    pending = dict(previous)
    pending[".htaccess"] = current[".htaccess"]
    pending.update(dict.fromkeys(previous.keys() & set(changed + removed)))
    save(pending)

    directories = set()
    for name in sorted(changed, key=lambda n: (n.endswith((".html", ".php", ".xml")), n)):
        for parent in reversed(Path(name).parents):
            if parent == Path(".") or parent in directories:
                continue
            try:
                ftp.mkd(str(parent))
            except ftplib.error_perm:
                # Only continue if the directory already exists and is accessible.
                ftp.cwd(str(parent))
                ftp.cwd(ROOT)
            directories.add(parent)
        print(f"Upload {name}", flush=True)
        with open(name, "rb") as stream:
            replace(ftp, name, stream)

    if removed:
        save({**pending, **current})
    for name in removed:
        print(f"Delete {name}", flush=True)
        try:
            ftp.delete(name)
        except ftplib.error_perm as error:
            # A retry may have already deleted this file. Some servers return
            # bare names from NLST and others include a directory prefix.
            if not str(error).startswith("550"):
                raise
            path = Path(name)
            if any(Path(item).name == path.name for item in ftp.nlst(str(path.parent))):
                raise
    save(current)


if __name__ == "__main__":
    site = inventory()
    with DeploymentFTP(context=ssl.create_default_context(), timeout=60) as client:
        client.connect(os.environ["FTP_HOST"])
        client.login(os.environ["FTP_USER"], os.environ["FTP_PASSWORD"])
        client.prot_p()
        sync(client, site)
