"""Install the three coordinates into a fresh MCFPP home and compile a consumer."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from build import BUILD, REPOSITORY
from packs import ROOT, PROJECTS, Library


def verify(jar, remote, add):
    BUILD.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=BUILD, prefix="consumer-"))
    project = work / "demo"
    print("Verifying in", work, flush=True)
    shutil.copytree(ROOT / "examples/demo/src", project / "src")
    config = (ROOT / "examples/demo/mcfpp.toml").read_text(encoding="utf-8")
    libs = [Library(name) for name in PROJECTS]
    if not remote:
        config += '\n[mcfpm]\ndefault-repository = "local"\n[mcfpm.repositories]\n'
        config += f'local = "{REPOSITORY.as_uri()}/"\n[mcfpm.bindings]\n'
        config += "".join(f'"{lib.group}" = "local"\n' for lib in libs)
    (project / "mcfpp.toml").write_text(config, encoding="utf-8")
    home = work / "home"
    home.mkdir()

    def run(*args):
        subprocess.run([shutil.which("java"), f"-Duser.home={home}", "--enable-native-access=ALL-UNNAMED",
                        "-jar", str(jar), *args], cwd=project, check=True)

    if add:
        for lib in libs:
            run("add", f"{lib.id}@{lib.version}")
    else:
        shutil.copyfile(ROOT / "examples/demo/mcfpp-packages.json", project / "mcfpp-packages.json")
        run("install")
    lock = (project / "mcfpp.lock").read_bytes()
    run("build", "--locked", "--offline", "-level=WARN")
    if lock != (project / "mcfpp.lock").read_bytes():
        raise ValueError("Offline compilation modified the lock")
    output = project / "build/community"
    data = output / "data"
    required = ["demo/function/main.mcfunction", "demo/function/on_delay.mcfunction",
                "bs.math/tags/function/gcd.json", "uuid/function/convert.mcfunction",
                "dah.sch/function/new.mcfunction", "dah.sch/advancement/new_player.json"]
    imports = (project / "src/main.mcfpp").read_text(encoding="utf-8").splitlines()
    for lib in libs:
        required += [f"{lib.namespace}/licenses/{name}.txt" for name in ("bindings", "notice")]
        required.append(f"{lib.namespace}/tags/function/load.json")
        if f"import {lib.group}:*" not in imports:
            raise ValueError(f"Missing group import for {lib.id}")
    for event in ("load", "tick"):
        tag = json.loads((data / f"minecraft/tags/function/{event}.json").read_bytes())
        print(event, tag["values"])
        owners = {ref.split(":")[0] for ref in tag["values"] if isinstance(ref, str)}
        expected = {lib.group for lib in libs if event == "load" or lib.name == "schedule"}
        if not expected <= owners:
            raise ValueError(f"Missing {event} callbacks")
    missing = [p for p in required if not (data / p).is_file()]
    if missing:
        raise ValueError(f"Missing packaged resources: {missing}")
    print("Verified", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--remote", action="store_true", help="Use the default live Maven repositories")
    parser.add_argument("--add", action="store_true", help="Install one coordinate at a time via mcfpp add")
    args = parser.parse_args()
    verify(args.jar.resolve(strict=True), args.remote, args.add)
