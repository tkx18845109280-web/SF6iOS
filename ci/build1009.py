"""Rebuild the Queen's Domain test host from the pinned BCD v1009 public release.
Adapted from tkx18845109280-web/strayFixOnDuo native_host.py, f930b1c.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import tarfile
import zipfile

ROOT = Path.cwd().resolve()
BCD = ROOT / "bcd"
OUT = ROOT / "transfer"
RECIPES = ROOT / "recipes"
RELEASE = "https://github.com/thebcd69/bcd-games/releases/download/v0.1.1009/"
SOURCE = "9097fa31ea828c8b6a7e5f90e6178c9a7c60b5cd95f3d1879e623eb402fc3716"
IPA = "15e19fe2bcb64c94526044d477da19e7a68574754cf6ffaebe6e4ec0d0a11f76"
WORKFLOW = "eb09ac4c7894e86ecda27b3eeab208336fd65c4250384ee0bb95b036091d5aba"
CONVERTER = "073f903be98e973ff38f4d79f2c48d61ef938754a77b1caedda79c9f05a068c2"
CONVERTER_URL = "https://raw.githubusercontent.com/willfaust/Madeira/8a8cabebe5fdf159af0a4c69fcff85b3b1fc4e05/app/Madeira/d3d12/libmetalirconverter.dylib"
OFFICIAL_COMMIT = "438afa440092752674b1fec42bdd890072cd0e49"
MARKER = b"[qd-va]"

# These are step start lines in the SHA-verified published recipe. The run
# commands come directly from that recipe, never from a mutable branch.
STEPS = {
    "wine": [1356, 1413, 1439, 1453, 1472, 1524, 1546, 1549, 1566, 1570, 1603, 1779, 1787, 1795,
        1803, 1811, 1819, 1828, 1836, 1844, 1850, 1858, 1865, 1870, 1877, 1883, 1891, 1900,
        2097, 2103, 2269, 2276, 2284, 2291, 2299, 2305, 2314, 2321, 2331, 2340, 2345, 2350,
        2372, 2381, 2383, 2395, 2457, 2465, 2472, 2479, 2644, 2682, 2685, 2694, 2703, 2713,
        2722, 2728, 6199],
    "fex": [2932, 2956, 2960, 2991],
    "graphics": [3191, 3199, 3222, 3295, 3300, 3304, 3307, 3313, 3321, 3326, 3331, 3336, 3341, 3346,
        3352, 3358, 3364, 3369, 3379, 3389, 3399, 3409, 3422, 3428, 3434, 3440, 3446, 3453,
        3463, 3469, 3476, 3483, 3493, 3499, 3506, 3512, 3515, 3521, 3529, 3546, 3553, 3563,
        3636, 3646, 3649, 3656, 3664, 3671, 3676, 3683, 3689, 3696, 3702, 3711, 3720, 3730,
        3737, 3744, 3752, 3763, 3774, 3784, 3795, 3804, 3812, 3818, 3823, 3830, 3836, 3842,
        3851, 3861, 3867, 3877, 3882, 3892, 3901, 3912, 3918, 3978, 3987, 3993, 4216, 4232],
    "link": [6218, 6241, 6276],
}
WINE_LIBS = ["lib"+s+".a" for s in ("ntdll_unix","wineserver","win32u_unix",
             "madeira_rppairing","avformat","avcodec","swresample","avutil",
             "gnutls","nettle","hogweed","gmp")]
FEX_LIBS = ["FEXCore/Source/libFEXCore.a","FEXCore/Source/libFEXCore_Base.a",
            "FEXCore/Source/libJemallocLibs.a","External/cephes/libcephes_128bit.a",
            "External/fmt/libfmt.a","External/SoftFloat-3e/libsoftfloat_3e.a",
            "External/xxhash/cmake_unofficial/libxxhash.a"]

def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def verify(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}")

def fetch(url, path, expected):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        tmp = path.with_name(path.name+".download")
        run(["curl","--fail","--silent","--show-error","--location","--retry","4",
             "--proto","=https","--proto-redir","=https","--output",str(tmp),url])
        verify(tmp, expected)
        tmp.replace(path)
    verify(path, expected)

def safe_name(name):
    p = PurePosixPath(name)
    if not p.parts or p.is_absolute() or ".." in p.parts or "\\" in name:
        raise ValueError(f"Unsafe archive member {name!r}")
    return p

def unpack_source(archive):
    # The published source contains only regular files and directories.
    with tarfile.open(archive, "r|xz") as t:
        for member in t:
            p = safe_name(member.name)
            if p.parts[0] != "bcd-0.1.1009" or not (member.isfile() or member.isdir()):
                raise ValueError(f"Unexpected source member {member.name}")
            path = BCD.joinpath(*p.parts[1:])
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(member) as src, path.open("xb") as dst:
                    shutil.copyfileobj(src,dst)
                path.chmod(member.mode & 0o777)

def prepare():
    commit = subprocess.check_output(["git","-C",str(ROOT/"publisher"),"rev-parse","HEAD"],text=True).strip()
    if commit != OFFICIAL_COMMIT:
        raise ValueError("The release publisher checkout is not the pinned revision")
    archive = Path(os.environ["RUNNER_TEMP"])/"BCD-source.tar.xz"
    fetch(RELEASE+"BCD-source.tar.xz", archive, SOURCE)
    unpack_source(archive)
    verify(BCD/".github/workflows/build-ipa.yml",WORKFLOW)
    verify(BCD/"build/ntdll-unix/virtual_ios.c","9c7a6fa0c4593b160f17718a42e0c610d52be3f376b134effe72739a25959063")
    patch = RECIPES/"patches/QueensDomain-BCD-1009.patch"
    run(["git","apply","--check",str(patch)],cwd=BCD)
    run(["git","apply",str(patch)],cwd=BCD)
    print("Available staging disk GiB",shutil.disk_usage(BCD).free//2**30,flush=True)

def published_step(lines, line):
    start=line-1
    if not lines[start].startswith("      - name: "):
        raise ValueError(f"Wrong upstream recipe anchor {line}")
    name=lines[start][14:].strip('"')
    idx=start+1
    while idx<len(lines) and not lines[idx].startswith("        run: "):
        if lines[idx].startswith("      - "):
            raise ValueError(f"{name}: no run command")
        idx+=1
    cmd=lines[idx][13:]
    if cmd == "|":
        block=[]
        for l in lines[idx+1:]:
            if l.strip() and not l.startswith("          "):
                break
            block.append(l[10:])
        cmd="\n".join(block).rstrip()
    # Documentation and service-worker tests have inputs the public source
    # excludes. Preserve the shell's actual patch and verification commands.
    cmd="\n".join(l for l in cmd.splitlines() if not l.lstrip().startswith("python3 tests/host/") or line in {2381,3191})
    if line==1603:
        cmd=cmd.replace("${{ steps.ffmpegcache.outputs.cache-hit }}","false")
    if "${{" in cmd or not cmd.strip():
        raise ValueError(f"{name}: unresolved input")
    return name, cmd

def execute_steps(phase):
    path=BCD/".github/workflows/build-ipa.yml"
    verify(path,WORKFLOW)
    lines=path.read_text().splitlines()
    env=dict(os.environ,GITHUB_WORKSPACE=str(BCD))
    if phase=="graphics":
        env["MADEIRA_MSC_INCLUDE"]=str(BCD/"madeira-d3d12/third_party/metal-shader-converter/include")
    for line in STEPS[phase]:
        name,shell=published_step(lines,line)
        print("::group::"+name,flush=True)
        run(["/bin/bash","-eo","pipefail","-c",shell],cwd=BCD,env=env)
        print("::endgroup::",flush=True)

def files_for(phase):
    if phase=="graphics":
        paths=[BCD/"app/Madeira/libdxmt_combined.a"]
    elif phase=="wine":
        paths=[BCD/"app/Madeira"/n for n in WINE_LIBS]
    else:
        base=BCD/"FEX/build-ios"
        files={base/n for n in FEX_LIBS}
        # Xcode uses generated FEX headers directly. Exclude object files
        # and build-system caches with per-run absolute paths.
        files.update(p for p in base.rglob("*") if p.is_file() and p.suffix in {".h",".hpp",".inl",".inc",".def"})
        paths=sorted(files)
    for p in paths:
        if not p.is_file() or (p.suffix==".a" and p.stat().st_size<=8):
            raise FileNotFoundError(p)
    return paths

def pack(phase):
    OUT.mkdir(parents=True,exist_ok=True)
    with tarfile.open(OUT/(phase+".tar.gz"),"w:gz",compresslevel=1) as archive:
        for path in files_for(phase):
            archive.add(path,arcname=path.relative_to(BCD),recursive=False)

def unpack_components():
    for phase in ("fex","graphics","wine"):
        with tarfile.open(OUT/(phase+".tar.gz")) as t:
            for m in t:
                p=safe_name(m.name)
                if not m.isfile() or not (p.parts[:2]==("FEX","build-ios") or p.parts[:2]==("app","Madeira")):
                    raise ValueError(f"Unexpected component path {p}")
                dst=BCD.joinpath(*p.parts)
                dst.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(m) as src,dst.open("wb") as out:
                    shutil.copyfileobj(src,out)
        files_for(phase)

def converter():
    path=BCD/"app/Madeira/d3d12/libmetalirconverter.dylib"
    fetch(CONVERTER_URL,path,CONVERTER)

def resource_stage():
    archive=Path(os.environ["RUNNER_TEMP"])/"official.ipa"
    fetch(RELEASE+"BCD.ipa",archive,IPA)
    directories={"gl","d3d12","legal","licenses","vulkan","compat","nls","soundfont","fonts-ja",
                 "aarch64-windows","arm64ec-windows","i386-windows","x86_64-vcruntime"}
    loose={"prefix-template.tar.gz","cacert.pem","recommendations.json","BCDThemes.json","compatibility.json","compatibility.json.sig",
           "madeira-jit.js","Madeira JIT.shortcut"}
    app=BCD/"app/Madeira"
    with zipfile.ZipFile(archive) as z:
        info=plistlib.loads(z.read("Payload/Madeira.app/Info.plist"))
        if (info["CFBundleVersion"],info["CFBundleIdentifier"])!=("1009","com.thebcd69.bcd"):
            raise ValueError("Unexpected original app")
        for ent in z.infolist():
            p=safe_name(ent.filename)
            if ent.is_dir() or p.parts[:2]!=("Payload","Madeira.app"):
                continue
            rel=p.parts[2:]
            if not rel or (rel[0] not in directories and not (len(rel)==1 and rel[0] in loose)):
                continue
            if stat.S_ISLNK(ent.external_attr>>16):
                raise ValueError(f"Unexpected symbolic link in game resources: {p}")
            dst=app.joinpath(*rel)
            dst.parent.mkdir(parents=True,exist_ok=True)
            with z.open(ent) as src,dst.open("wb") as out:
                shutil.copyfileobj(src,out)
        # Used to compare ABI and present/absent executable JIT reservations.
        stock=Path(os.environ["RUNNER_TEMP"])/"Madeira.stock"
        with z.open("Payload/Madeira.app/Madeira") as src, stock.open("wb") as out:
            shutil.copyfileobj(src,out)
    # deps.sh checks the original upstream bytes before any bundle re-signing.
    dst=app/"d3d12/libmetalirconverter.dylib"
    dst.unlink()
    converter()
    return stock

def mach(path):
    data=path.read_bytes()
    magic,cpu,sub,filetype,ncmd=struct.unpack_from("<5I",data)
    if (magic,cpu,filetype)!=(0xfeedfacf,0x100000c,2):
        raise ValueError("Invalid arm64 Mach-O executable")
    out={"subtype":sub,"dylibs":[],"reservations":{}}
    pos=32
    for _ in range(ncmd):
        cmd,size=struct.unpack_from("<II",data,pos)
        if cmd==0x32:
            out["platform"],out["minos"],out["sdk"]=struct.unpack_from("<3I",data,pos+8)
        if cmd==0x1b:
            out["uuid"]=data[pos+8:pos+24].hex()
        if cmd in {0xc,0x80000018,0x8000001f}:
            off=struct.unpack_from("<I",data,pos+8)[0]
            out["dylibs"].append((cmd,data[pos+off:pos+size].split(b"\0")[0].decode()))
        if cmd==0x19:
            ns=struct.unpack_from("<I",data,pos+64)[0]
            for i in range(ns):
                ptr=pos+72+i*80
                sec=data[ptr:ptr+16].rstrip(b"\0").decode()
                seg=data[ptr+16:ptr+32].rstrip(b"\0").decode()
                length=struct.unpack_from("<Q",data,ptr+40)[0]
                if length>=128*2**20:
                    out["reservations"][seg+","+sec]=length
        pos+=size
    if out.get("platform")!=2:
        raise ValueError("Host is not built for physical iOS")
    out["dylibs"].sort()
    out["patch_marker"]=MARKER in data
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("task",choices=("prepare","test-steps","run","pack"))
    parser.add_argument("phase",nargs="?")
    opt=parser.parse_args()
    if opt.task=="prepare":
        prepare()
    elif opt.task=="test-steps":
        path=Path(opt.phase) if opt.phase else BCD/".github/workflows/build-ipa.yml"
        verify(path,WORKFLOW)
        lines=path.read_text(encoding="utf8").splitlines()
        for phase,indices in STEPS.items():
            for idx in indices:
                name,cmd=published_step(lines,idx)
                print(f"{phase:10} {idx:5} {name}")
    elif opt.task=="run":
        if opt.phase=="graphics":
            converter()
            # All 470 source-repository blobs occur unchanged in the public
            # source archive. DXMT embeds git describe in its shader cache ID.
            dxmt=BCD/"dxmt"
            rev="55cecd983b1dc224a9cbd84ed4c682eb26a37ac7"
            run(["git","init","--quiet"],cwd=dxmt)
            run(["git","fetch","--quiet","--depth=1","--filter=blob:none","--no-tags",
                 "https://github.com/thebcd69/bcd-dxmt.git",rev],cwd=dxmt)
            run(["git","update-ref","HEAD",rev],cwd=dxmt)
        execute_steps(opt.phase)
    elif opt.task=="pack":
        pack(opt.phase)
