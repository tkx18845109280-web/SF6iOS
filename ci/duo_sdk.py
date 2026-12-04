"""Select a hosted Xcode with an iPhone SDK that recognizes the Duo display."""
import os
from pathlib import Path
import subprocess

options = {}
for app in Path("/Applications").glob("Xcode*.app"):
    developer = (app / "Contents/Developer").resolve()
    if developer in options or not developer.is_dir():
        continue
    probe = subprocess.run(
        ["xcrun", "--sdk", "iphoneos", "--show-sdk-version"],
        env=dict(os.environ, DEVELOPER_DIR=str(developer)),
        capture_output=True, text=True,
    )
    if probe.returncode == 0:
        version = tuple(map(int, probe.stdout.strip().split(".")))
        if version >= (27, 1):
            options[developer] = (version[:2] == (27, 2), version >= (27, 2), "beta" not in app.name.lower(), version)
if not options:
    raise SystemExit("The runner has no iPhoneOS SDK 27.1+")
selected = max(options, key=options.get)
print(selected, options[selected][-1])
with open(os.environ["GITHUB_ENV"], "a") as f:
    print(f"DEVELOPER_DIR={selected}", file=f)
