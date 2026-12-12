"""Publish a verified release to the MCFPP Nexus hosted repository."""

import argparse
import base64
import os
import secrets
import urllib.error
import urllib.request

from build import REPOSITORY, descriptor, pom
from packs import PROJECTS, Library, read_zip, sha

SERVER = "nexus.mcfpp.top"
REPO = "maven-releases"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(method, path, data=None, headers=None):
    credentials = (os.environ["NEXUS_USERNAME"] + ":" + os.environ["NEXUS_PASSWORD"]).encode()
    auth = "Basic " + base64.b64encode(credentials).decode()
    req = urllib.request.Request(f"https://{SERVER}{path}", data, headers or {}, method=method)
    req.add_header("User-Agent", "MCFPP-Community-Libraries/1.0")
    req.add_unredirected_header("Authorization", auth)
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=90) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if method == "GET" and error.code == 404:
            return None
        raise RuntimeError(f"Nexus {method} {path}: HTTP {error.code}") from error


def assets(lib):
    folder = REPOSITORY / lib.directory
    files = {}
    for ext, classifier in (("mcfpkg", ""), ("zip", "mcfpp"), ("zip", "datapack"), ("pom", "")):
        filename = lib.base + ("-" + classifier if classifier else "") + "." + ext
        files[ext, classifier] = (filename, (folder / filename).read_bytes())
    compiled = files["zip", "mcfpp"][1]
    vanilla = files["zip", "datapack"][1]
    if files["mcfpkg", ""][1] != descriptor(lib, compiled, vanilla) or files["pom", ""][1] != pom(lib):
        raise ValueError("Stale descriptor or POM. Rebuild the library.")
    entries = read_zip(compiled)
    notice = f"datapack/{lib.name}/data/{lib.namespace}/licenses/notice.txt"
    if lib.author.encode() not in entries[notice] or lib.author.encode() not in read_zip(vanilla)["NOTICE.txt"]:
        raise ValueError("Missing upstream attribution")
    return files


def compare(lib, files):
    found = 0
    for filename, data in files.values():
        remote = request("GET", f"/repository/{REPO}/{lib.directory.as_posix()}/{filename}")
        if remote is not None:
            if sha(remote) != sha(data):
                raise ValueError(f"Different file already exists: {filename}")
            found += 1
    if 0 < found < len(files):
        raise ValueError(f"Partial release for {lib.id}@{lib.version}")
    return found == len(files)


def upload(lib, files):
    boundary = "mcfpp-" + secrets.token_hex(20)
    chunks = []

    def part(name, value, filename=None):
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="maven2.{name}"'
        if filename:
            header += f'; filename="{filename}"\r\nContent-Type: application/octet-stream'
        chunks.extend([(header + "\r\n\r\n").encode(), value if filename else value.encode(), b"\r\n"])

    part("groupId", lib.group)
    part("artifactId", lib.artifact)
    part("version", lib.version)
    part("generate-pom", "false")
    for n, ((extension, classifier), (filename, content)) in enumerate(files.items(), 1):
        part(f"asset{n}", content, filename)
        part(f"asset{n}.extension", extension)
        if classifier:
            part(f"asset{n}.classifier", classifier)
    chunks.append(f"--{boundary}--\r\n".encode())
    request("POST", f"/service/rest/v1/components?repository={REPO}", b"".join(chunks),
            {"Content-Type": f"multipart/form-data; boundary={boundary}"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", nargs="+", choices=PROJECTS)
    parser.add_argument("--publish", action="store_true", help="Upload absent releases and verify their bytes")
    args = parser.parse_args()
    pending = []
    for name in dict.fromkeys(args.modules):
        lib = Library(name)
        files = assets(lib)
        if compare(lib, files):
            print("Verified existing release", lib.id, lib.version)
        else:
            print("Available", lib.id, lib.version, flush=True)
            pending.append((lib, files))
    if args.publish:
        for lib, files in pending:
            upload(lib, files)
            if not compare(lib, files):
                raise RuntimeError(f"Upload missing: {lib.id}")
            print("Published and verified", lib.id, lib.version, flush=True)
