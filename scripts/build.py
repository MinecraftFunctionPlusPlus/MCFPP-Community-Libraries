"""Compile a module and build both Maven classifiers in a local repository."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from packs import HOME, LOCK, PROJECTS, ROOT, Library, archive, sha

BUILD = ROOT / "build"
REPOSITORY = BUILD / "repository"


def compile_library(lib, resources, jar):
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        work = Path(tmp) / lib.name
        shutil.copytree(lib.project / "src", work / "src")
        shutil.copyfile(lib.project / "mcfpp.toml", work / "mcfpp.toml")
        for name, data in resources.items():
            path = work / "upstream" / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        subprocess.run([shutil.which("java"), "--enable-native-access=ALL-UNNAMED", "-jar", str(jar),
                        "build", "--offline", "-level=WARN"], cwd=work, check=True)
        export = work / "build"
        entries = {name: (export / name).read_bytes() for name in ["bin.mclib", "module.json"]}
        for name, original in resources.items():
            path = f"datapack/{lib.name}/data/{name}"
            entries[path] = (export / path).read_bytes()
            if entries[path] != original:
                raise ValueError(f"Resource changed during export: {path}")
        return archive(entries)


def descriptor(lib, compiled, vanilla):
    def asset(kind, classifier, blob):
        return dict(type=kind, classifier=classifier, extension="zip", sha256=sha(blob),
                    size=len(blob), executable=False, requires=[])
    native = asset("minecraft.datapack", "datapack", vanilla)
    source = LOCK[lib.key]
    native["source"] = dict(kind="upstream-zip", uri=source["url"], sha256=source["sha256"],
                            immutableVersion="sha256:" + source["sha256"], redistributionLicense=lib.license)
    license_id = "MIT AND " + lib.license if "MIT" not in lib.license else lib.license
    manifest = dict(schema=1, packageId=lib.id, version=lib.version, license=license_id,
                    minecraft=lib.config["version"], dependencies=[], features=[],
                    tool=dict(consumerProfile="all", defaultRepository="central", repositories={},
                              bindings={}, options={}),
                    artifacts=[asset("compiler.mcfpp.library", "mcfpp", compiled), native])
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()


def pom(lib):
    project = ET.Element("project", xmlns="http://maven.apache.org/POM/4.0.0")
    for name, value in dict(modelVersion="4.0.0", groupId=lib.group, artifactId=lib.artifact,
                            version=lib.version, packaging="mcfpkg", name=lib.title,
                            description=f"{lib.title} by {lib.author}. MCFPP bindings maintained by MCFPP Community Libraries.",
                            url=f"https://github.com/{lib.repo}").items():
        ET.SubElement(project, name).text = value
    licenses = ET.SubElement(project, "licenses")
    for code in dict.fromkeys(["MIT", *lib.license.split(" AND ")]):
        entry = ET.SubElement(licenses, "license")
        ET.SubElement(entry, "name").text = code
        ET.SubElement(entry, "url").text = f"https://spdx.org/licenses/{code}.html"
    developers = ET.SubElement(project, "developers")
    for name, url, role in [(lib.author, f"https://github.com/{lib.repo}", "Upstream author"),
                            ("MCFPP Community Libraries contributors", HOME, "MCFPP bindings and packaging")]:
        dev = ET.SubElement(developers, "developer")
        ET.SubElement(dev, "name").text = name
        ET.SubElement(dev, "url").text = url
        ET.SubElement(ET.SubElement(dev, "roles"), "role").text = role
    scm = ET.SubElement(project, "scm")
    ET.SubElement(scm, "url").text = HOME
    ET.SubElement(scm, "tag").text = lib.tag
    ET.indent(project)
    return ET.tostring(project, encoding="utf-8", xml_declaration=True)


def build(lib, jar, offline):
    resources, vanilla = lib.prepare(offline)
    compiled = compile_library(lib, resources, jar)
    folder = REPOSITORY / lib.directory
    folder.mkdir(exist_ok=True, parents=True)
    for suffix, data in [("-mcfpp.zip", compiled), ("-datapack.zip", vanilla),
                         (".mcfpkg", descriptor(lib, compiled, vanilla)), (".pom", pom(lib))]:
        (folder / (lib.base + suffix)).write_bytes(data)
    # Only for this local test repository. Nexus maintains its own version list.
    metadata = ET.fromstring(f"<metadata><groupId>{lib.group}</groupId><artifactId>{lib.artifact}</artifactId>"
                             f"<versioning><versions><version>{lib.version}</version></versions></versioning></metadata>")
    (folder.parent / "maven-metadata.xml").write_bytes(ET.tostring(metadata))
    print(f"{lib.id}@{lib.version} -> {folder}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--only", choices=PROJECTS)
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    for name in ([args.only] if args.only else PROJECTS):
        build(Library(name), args.jar.resolve(strict=True), args.offline)
