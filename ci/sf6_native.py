"""Rebuild the Wine address placement object and link the BCD 0.1.724 host."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import build724 as upstream


def defined_symbols(path):
    return set(upstream.run(
        ["xcrun", "nm", "-gjU", str(path)], capture_output=True, text=True
    ).stdout.splitlines())


def build_allocation_object():
    recipe = upstream.BCD / ".github/workflows/build-ipa.yml"
    upstream.verify(recipe, upstream.WORKFLOW)
    lines = recipe.read_text().splitlines()
    env = dict(os.environ, GITHUB_WORKSPACE=str(upstream.BCD))
    for step in (1315, 1372, 1398, 1412, 1431, 1483):
        name, command = upstream.published_step(lines, step)
        print(f"::group::{name}", flush=True)
        upstream.run(["bash", "-eo", "pipefail", "-c", command],
                     cwd=upstream.BCD, env=env)
        print("::endgroup::", flush=True)

    folder = upstream.BCD / "build/ntdll-unix"
    script = (folder / "build.sh").read_text()
    marker = '\n# iOS-Madeira 2026-07-05 (Steam S0): compile a DLL'
    declaration = 'compile_one "$BUILD_DIR/virtual_ios.c" "virtual"'
    assert script.count(marker) == script.count(declaration) == 1
    compile_script = folder / "build-sf6-object.sh"
    compile_script.write_text(script.split(marker, 1)[0] + "\n" + declaration +
                              '\ntest "$FAILED" -eq 0\n')
    upstream.run(["bash", str(compile_script)], cwd=upstream.BCD)
    return folder / "obj/virtual.o"


def replace_archive_object(new):
    library = upstream.BCD / "app/Madeira/libntdll_unix.a"
    work = Path(os.environ["RUNNER_TEMP"]) / "sf6-wine-abi"
    work.mkdir()
    ar = ["xcrun", "ar"]
    members = upstream.run(ar + ["-t", str(library)], text=True,
                           capture_output=True).stdout.splitlines()
    assert members.count("virtual.o") == 1
    upstream.run(ar + ["-x", str(library), "virtual.o"], cwd=work)
    assert defined_symbols(work / "virtual.o") == defined_symbols(new)
    assert b"[sf6-va-data]" in new.read_bytes()
    upstream.run(ar + ["-r", str(library), str(new)])
    upstream.run(["xcrun", "ranlib", str(library)])
    assert members == upstream.run(ar + ["-t", str(library)], text=True,
                                   capture_output=True).stdout.splitlines()


def main():
    upstream.prepare()
    upstream.unpack_components()
    patch = upstream.RECIPES / "patches/sf6-wine-pressure-data-spill.patch"
    upstream.run(["git", "apply", "--check", str(patch)], cwd=upstream.BCD)
    upstream.run(["git", "apply", str(patch)], cwd=upstream.BCD)
    replace_archive_object(build_allocation_object())

    about = upstream.BCD / "app/Madeira/BCDSettingsAbout.swift"
    credits = about.read_text()
    anchor = "backend.credits()"
    assert credits.count(anchor) == 1
    about.write_text(credits.replace(anchor, (
        'Text("Includes work from BCD by thebcd69 (https://github.com/thebcd69/bcd-games)")\n'
        '                Text("Unofficial SF6 compatibility build · 2026-12-04")\n'
        '                backend.credits()'
    )))
    stock = upstream.mach(upstream.resource_stage())
    upstream.execute_steps("link")
    archive = Path(os.environ["RUNNER_TEMP"]) / "SF6-Madeira.xcarchive"
    log = upstream.BCD / "archive.log"
    with log.open("w") as stream:
        result = subprocess.run(
            ["xcodebuild", "-project", "app/Madeira.xcodeproj", "-scheme", "Madeira",
             "-sdk", "iphoneos", "-configuration", "Debug", "-destination",
             "generic/platform=iOS", "CODE_SIGNING_ALLOWED=NO", "ENABLE_DEBUG_DYLIB=NO",
             "ARCHS=arm64", "GCC_PREPROCESSOR_DEFINITIONS=$(inherited) BCD_POOL_BSS_MB=0",
             "archive", "-archivePath", str(archive)], cwd=upstream.BCD, stdout=stream,
            stderr=subprocess.STDOUT
        )
    if result.returncode:
        for line in log.read_text(errors="replace").splitlines():
            if "error:" in line or "Undefined symbols" in line:
                print(line, flush=True)
        raise SystemExit(result.returncode)
    host = archive / "Products/Applications/Madeira.app/Madeira"
    rebuilt = upstream.mach(host)
    for field in ("platform", "minos", "subtype", "reservations"):
        if stock[field] != rebuilt[field]:
            raise ValueError(f"Native ABI differs in {field}")
    assert rebuilt["uuid"] != stock["uuid"]
    raw = host.read_bytes()
    assert b"[sf6-va-data]" in raw and b"MADEIRA_SF6_PRESSURE_DATA_SPILL" in raw
    assert b"RA2TouchCommander724" not in raw
    assert set(stock["dylibs"]) <= set(rebuilt["dylibs"])
    for _, dependency in set(rebuilt["dylibs"]) - set(stock["dylibs"]):
        assert dependency.startswith(("/usr/lib/", "/System/Library/Frameworks/"))

    output = upstream.ROOT / "sf6-native-result"
    output.mkdir()
    shutil.copy2(host, output / "Madeira")
    (output / "build.json").write_text(json.dumps({
        "release_commit": upstream.OFFICIAL_COMMIT,
        "stock_ipa_sha256": upstream.IPA,
        "host_sha256": upstream.sha(host),
        "patch_sha256": upstream.sha(patch),
        "workflow_commit": os.environ["GITHUB_SHA"],
        "official": stock,
        "rebuilt": rebuilt,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()

