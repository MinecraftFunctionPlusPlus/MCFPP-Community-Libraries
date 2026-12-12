"""Prepare each upstream project and the MCFPP module that calls it."""

import hashlib
import io
import json
import tomllib
import urllib.request
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "upstream.json").read_text(encoding="utf-8"))
HOME = "https://github.com/MinecraftFunctionPlusPlus/MCFPP-Community-Libraries"
PROJECTS = {
    "bookshelf": ("Bookshelf", "mcbookshelf/bookshelf", "Gunivers", "bookshelf-suite.zip", "MPL-2.0 AND 0BSD"),
    "uuidhex": ("UUID Hex", "CJDevZ/UUID-Hex", "CJDev", "uuid-hex.zip", "MIT"),
    "schedule": ("D Better Schedule", "Dahesor/D-Better-Schedule", "Dahesor", "better-schedule.zip", "MIT AND Unlicense"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(files):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as out:
        for key, data in sorted(files.items()):
            entry = ZipInfo(key)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            out.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


def read_zip(data):
    with ZipFile(io.BytesIO(data)) as z:
        files = {}
        for entry in z.infolist():
            name = entry.filename
            if entry.is_dir():
                continue
            if (name in files or "\\" in name or ":" in name or
                    any(part in ("", ".", "..") for part in name.split("/"))):
                raise ValueError(f"Invalid ZIP entry {name}")
            files[name] = z.read(entry)
        return files


def fetch(key, offline):
    source = LOCK[key]
    path = ROOT / "build" / "downloads" / key
    if path.is_file():
        data = path.read_bytes()
    elif offline:
        raise FileNotFoundError(path)
    else:
        request = urllib.request.Request(source["url"], headers={"User-Agent": "MCFPP-Community-Libraries"})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read()
    if sha(data) != source["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {key}")
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def merge_module(files, path, data):
    previous = files.get(path)
    if previous is None or previous == data:
        files[path] = data
        return
    if path not in ("bs.load/tags/function/process/enumerate.json",
                    "bs.load/tags/function/process/resolve.json"):
        raise ValueError(f"Conflicting resources: {path}")
    first, second = json.loads(previous), json.loads(data)
    if set(first) != {"values"} or set(second) != {"values"}:
        raise ValueError(f"Unexpected tag metadata: {path}")
    first["values"] = list(dict.fromkeys(first["values"] + second["values"]))
    files[path] = json.dumps(first, separators=(",", ":")).encode()


class Library:
    def __init__(self, name):
        self.name = name
        self.project = ROOT / name
        self.config = tomllib.loads((self.project / "mcfpp.toml").read_text(encoding="utf-8"))
        self.title, self.repo, self.author, self.key, self.license = PROJECTS[name]
        self.id = self.config["library"]["coordinate"]
        self.version = self.config["library"]["version"]
        self.upstream_version = self.version.split("-mcfpp.", 1)[0]
        self.group, self.artifact = self.id.split(":")
        if self.id != "io.github." + self.repo.lower().replace("/", ":"):
            raise ValueError("Coordinates must match upstream repository")
        self.tag = f"{name}/v{self.version}"
        self.base = f"{self.artifact}-{self.version}"
        self.directory = Path(*self.group.split(".")) / self.artifact / self.version
        self.namespace = self.config["namespace"]
        if self.namespace != self.group:
            raise ValueError(f"MCFPP namespace must match the Maven group {self.group}")

    def prepare(self, offline):
        origin = f"{self.title} by {self.author}\nhttps://github.com/{self.repo}\n{self.license}\n"
        native = read_zip(fetch(self.key, offline))
        notices = {}
        if self.name == "bookshelf":
            notices["mpl.txt"] = fetch("bs-license.txt", offline)
            notices["load.txt"] = fetch("load-license.txt", offline)
            origin += (f"Copyright (c) 2026 Gunivers\nhttps://github.com/{self.repo}/tree/v{self.upstream_version}\n"
                       "Bookshelf sources in data/ are under MPL-2.0. Lantern Load (data/load) is under 0BSD.\n"
                       "Copyright (c) 2020-2021 Lue, https://github.com/LanternMC/load\n")
            names = [k for k in LOCK if k.startswith("bs-") and k.endswith(".zip")]
            change = ("Includes bs.math, bs.color, bs.bitwise, bs.string, bs.random, bs.xp and bs.log. "
                      "MCFPP deduplicated shared loader files and merged the enumerate and resolve tags. "
                      "The modified Bookshelf files remain under MPL-2.0.\n")
        else:
            notices["upstream.txt"] = native["LICENSE"]
            names = [self.key]
            if self.name == "schedule":
                notices["gu.txt"] = native["data/gu/LICENSE"]
                change = "Includes gu under the Unlicense. Its license is in gu.txt.\n"
            else:
                change = "The MCFPP module includes only modern singular function directories.\n"

        # A separate vanilla classifier retains the upstream distribution, including its icon.
        native["NOTICE.txt"] = (origin + f"\nPackaged by MCFPP Community Libraries\n{HOME}\n").encode()
        for filename, body in notices.items():
            native["licenses/" + filename] = body

        resources = {}
        for key in names:
            for path, body in read_zip(fetch(key, offline)).items():
                if not path.startswith("data/") or path == "data/gu/LICENSE" or "/functions/" in path:
                    continue
                merge_module(resources, path.removeprefix("data/"), body)

        # Each module has a private lifecycle tag. MCFPP combines its @Load/@Tick callbacks.
        notices["notice.txt"] = (origin + change +
            "MCFPP moved the Minecraft lifecycle tags into the binding namespace.\n"
            f"Bindings by MCFPP Community Libraries contributors, MIT\n{HOME}/tree/{self.tag}/{self.name}\n").encode()
        notices["bindings.txt"] = (ROOT / "LICENSE").read_bytes()
        for filename, body in notices.items():
            resources[f"{self.namespace}/licenses/{filename}"] = body

        for event in ("load", "tick"):
            path = f"minecraft/tags/function/{event}.json"
            if path not in resources:
                continue
            tag = json.loads(resources.pop(path))
            if event == "load":
                # Keep non-command resources reachable in compilers that prune library files.
                refs = [f"{self.namespace}:{Path(k).stem}" for k in notices]
                refs += [f"{p.split('/')[0]}:{p.split('/', 2)[2][:-5]}" for p in resources
                         if "/advancement/" in p and p.endswith(".json")]
                tag["mcfpp"] = {"resources": refs}
            resources[f"{self.namespace}/tags/function/{event}.json"] = json.dumps(tag, sort_keys=True).encode()
        return resources, archive(native)
