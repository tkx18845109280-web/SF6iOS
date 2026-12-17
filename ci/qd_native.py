"""Link and verify an opt-in Queen’s Domain test host based on BCD 0.1.1009."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import build1009 as upstream


def main():
    upstream.prepare()
    upstream.unpack_components()
    patch = upstream.RECIPES / "patches/QueensDomain-BCD-1009.patch"
    assert b"[qd-va]" in (upstream.BCD/"app/Madeira/libntdll_unix.a").read_bytes()
    about = upstream.BCD / "app/Madeira/BCDSettingsAbout.swift"
    credits = about.read_text()
    anchor = "backend.credits()"
    assert credits.count(anchor) == 1
    about.write_text(credits.replace(anchor, (
        'Text("Includes work from BCD by thebcd69 (https://github.com/thebcd69/bcd-games)")\n'
        '                Text("Unofficial Queens Domain CPU test · 2026-12-17")\n'
        '                backend.credits()'
    )))
    stock = upstream.mach(upstream.resource_stage())
    upstream.execute_steps("link")
    archive = Path(os.environ["RUNNER_TEMP"]) / "QD-Madeira.xcarchive"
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
    assert b"[qd-va]" in raw and b"MADEIRA_QD_VA_HINT" in raw
    assert rebuilt["patch_marker"] and not stock["patch_marker"]
    assert set(stock["dylibs"]) <= set(rebuilt["dylibs"])
    for _, dependency in set(rebuilt["dylibs"]) - set(stock["dylibs"]):
        assert dependency.startswith(("/usr/lib/", "/System/Library/Frameworks/"))

    output = upstream.ROOT / "qd-native-result"
    output.mkdir()
    exports = subprocess.check_output(["xcrun", "dyld_info", "-exports", str(host)], text=True)
    for sym in ("macdrv_functions", "get_win_data", "release_win_data",
                "macdrv_view_create_metal_view", "macdrv_view_get_metal_layer",
                "macdrv_view_release_metal_view"):
        assert any(line.rstrip().endswith("_"+sym) for line in exports.splitlines()), sym
    # Same ad-hoc entitlement metadata as upstream. No identity or device profile.
    tmp = Path(os.environ["RUNNER_TEMP"])
    upstream.run(["ditto","-x","-k",str(tmp/"official.ipa"),str(tmp/"staged")])
    app = tmp/"staged/Payload/Madeira.app"
    shutil.copy2(host,app/"Madeira")
    upstream.run(["codesign","--force","--sign","-","--timestamp=none",
                  "--generate-entitlement-der","--entitlements",
                  str(upstream.BCD/"app/Madeira/Sideload.entitlements"),str(app)])
    upstream.run(["codesign","--verify","--strict",str(app)])
    host = app/"Madeira"
    shutil.copy2(host, output / "Madeira")
    shutil.copy2(app/"_CodeSignature/CodeResources",output/"CodeResources")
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

