"""Rebuild the SF6 compatibility host from the pinned BCD v724 public release.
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
RELEASE = "https://github.com/thebcd69/bcd-games/releases/download/v0.1.724/"
SOURCE = "da0169cbc549893bf34a03c9285b3cf31a22f93b0241f4effa7bc20a00da3908"
IPA = "6a85ef2006b1210c8ec63ca350cfccf2b4f33cb3a2b3b5b646dabc38fb905d15"
WORKFLOW = "46e55addd562077e00454d7ff846c85c483d7c0bc19177583a805f9520b18656"
CONVERTER = "073f903be98e973ff38f4d79f2c48d61ef938754a77b1caedda79c9f05a068c2"
CONVERTER_URL = "https://raw.githubusercontent.com/willfaust/Madeira/8a8cabebe5fdf159af0a4c69fcff85b3b1fc4e05/app/Madeira/d3d12/libmetalirconverter.dylib"
OFFICIAL_COMMIT = "6f501aeb2f303b8f30db4e7052aa9806f73ded7f"
MARKER = b"RA2TouchCommander724"

# These are step start lines in the SHA-verified published recipe. The run
# commands come directly from that recipe, never from a mutable branch.
STEPS = {'wine': [1315, 1372, 1398, 1412, 1431, 1483, 1505, 1508, 1525, 1529, 1562, 1738, 1746, 1754, 1762, 1770,
          1778, 1787, 1795, 1803, 1809, 1817, 1824, 1829, 1836, 1842, 1850, 1859, 2056, 2062, 2222, 2229,
          2237, 2244, 2252, 2258, 2267, 2274, 2284, 2293, 2315, 2324, 2326, 2338, 2400, 2408, 2415, 2422,
          2587, 2625, 2634, 2643, 2653, 2662, 2668, 6099],
 'fex': [2872, 2896, 2900, 2931],
 'graphics': [3129, 3137, 3160, 3233, 3238, 3242, 3245, 3251, 3259, 3264, 3269, 3274, 3279, 3284, 3290,
              3296, 3302, 3307, 3317, 3327, 3337, 3347, 3360, 3366, 3372, 3378, 3384, 3391, 3401, 3407,
              3417, 3423, 3430, 3436, 3439, 3445, 3451, 3468, 3475, 3485, 3558, 3568, 3571, 3578, 3586,
              3593, 3598, 3605, 3611, 3618, 3624, 3633, 3642, 3652, 3659, 3666, 3674, 3685, 3696, 3706,
              3717, 3726, 3734, 3740, 3745, 3752, 3758, 3764, 3773, 3783, 3789, 3799, 3804, 3814, 3823,
              3834, 3840, 3900, 3909, 4126, 4142],
 'link': [6118, 6141, 6176]}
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
            if p.parts[0] != "bcd-0.1.724" or not (member.isfile() or member.isdir()):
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
    cmd="\n".join(l for l in cmd.splitlines() if not l.lstrip().startswith("python3 tests/host/") or line in {2324,3129})
    if line==1562:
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
    loose={"prefix-template.tar.gz","cacert.pem","recommendations.json","BCDThemes.json",
           "madeira-jit.js","Madeira JIT.shortcut"}
    app=BCD/"app/Madeira"
    with zipfile.ZipFile(archive) as z:
        info=plistlib.loads(z.read("Payload/Madeira.app/Info.plist"))
        if (info["CFBundleVersion"],info["CFBundleIdentifier"])!=("724","com.thebcd69.bcd"):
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
