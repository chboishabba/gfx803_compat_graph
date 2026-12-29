#!/usr/bin/env python3
"""Read-only runtime file provenance; no HIP initialization."""
import hashlib
import os
import stat
from pathlib import Path

FAMILIES=("libamdhip64.so","libhsa-runtime64.so","libtorch_hip.so")
def fingerprint(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def family(path):
    name=Path(path).name.removesuffix(" (deleted)")
    return next((x for x in FAMILIES if name==x or name.startswith(x+".")),None)

def file_identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode):raise ValueError("regular file required")
        for block in iter(lambda:f.read(1048576),b""):h.update(block)
        b=os.fstat(f.fileno())
    if fingerprint(a)!=fingerprint(b) or fingerprint(b)!=fingerprint(Path(path).stat()):
        raise ValueError("file changed during hashing")
    return dict(path=str(Path(path).resolve()),sha256=h.hexdigest(),
                inode=a.st_ino,device=a.st_dev,size=a.st_size,
                mtime_ns=a.st_mtime_ns,ctime_ns=a.st_ctime_ns)

def mapped_identity(lines):
    result={};cache={}
    for line in lines:
        parts=line.split(None,5)
        if len(parts)!=6:continue
        path=parts[5]
        name=family(path)
        if name is None:continue
        if path.endswith(" (deleted)") or not path.startswith("/"):
            raise ValueError("unverifiable mapped library")
        if path not in cache:cache[path]=file_identity(path)
        identity=cache[path]
        if fingerprint(Path(path).stat())!=tuple(identity[k] for k in ("device","inode","size","mtime_ns","ctime_ns")):
            raise ValueError("mapped file changed after hashing")
        # Check file matches mapped inode and device, not just pathname.
        maj,minr=(int(x,16) for x in parts[3].split(":"))
        if identity["inode"]!=int(parts[4]) or (os.major(identity["device"]),os.minor(identity["device"]))!=(maj,minr):
            raise ValueError("mapped library identity mismatch")
        if name in result and result[name]!=identity:
            raise ValueError("multiple mapped identities")
        result[name]=identity
    if set(result)!=set(FAMILIES):raise ValueError("incomplete mapped runtime")
    return result

def verify_expected(observed,expected):
    if set(observed)!=set(FAMILIES) or set(expected)!=set(FAMILIES):
        raise ValueError("require all three expected hashes")
    if any(observed[k]["sha256"]!=expected[k] for k in FAMILIES):
        raise ValueError("runtime hash mismatch")

def pci_identity(bdf,root=Path("/sys/bus/pci/devices"),allow_display=False):
    """Read-only PCI identity. Does not prove hardware is independent/recoverable."""
    import re
    if not isinstance(bdf,str) or not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]",bdf):
        raise ValueError("explicit PCI BDF required")
    p=root/bdf
    fields={k:(p/k).read_text().strip() for k in ("vendor","device","subsystem_vendor","subsystem_device","class","boot_vga")}
    if fields["vendor"]!="0x1002" or not fields["class"].startswith("0x03") or fields["boot_vga"] not in ("0","1") or (fields["boot_vga"]=="1" and not allow_display):
        raise ValueError("refuse boot VGA or non-AMD display device")
    if (p/"driver").resolve().name!="amdgpu":raise ValueError("amdgpu device required")
    return dict(bdf=bdf,**fields)

def hip_pci_identity(identity,expected):
    """Resolve actual HIP ordinal zero via the already identity-checked library."""
    import ctypes
    lib=ctypes.CDLL(identity["libamdhip64.so"]["path"])
    fn=lib.hipDeviceGetPCIBusId
    fn.argtypes=[ctypes.c_char_p,ctypes.c_int,ctypes.c_int]
    fn.restype=ctypes.c_int
    buf=ctypes.create_string_buffer(32)
    if fn(buf,len(buf),0)!=0:raise ValueError("HIP PCI identity unavailable")
    observed=pci_identity(buf.value.decode("ascii").lower(),allow_display=expected.get("boot_vga")=="1")
    if observed!=expected:raise ValueError("HIP device differs from selected PCI identity")
    return observed


def manifest(paths):
    """Explicit intended files, not an inference of the dynamic loader route."""
    if set(paths)!=set(FAMILIES):raise ValueError("require all three runtime paths")
    result={}
    for name,path in paths.items():
        if family(path)!=name:raise ValueError("runtime family mismatch")
        result[name]=file_identity(path)["sha256"]
    return result


def main():
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("hip","hsa","torch-hip","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    try:result=manifest(dict(zip(FAMILIES,(a.hip,a.hsa,a.torch_hip))))
    except (OSError,ValueError) as exc:p.error(str(exc))
    with a.output.open("x") as f:
        json.dump(result,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())

if __name__=="__main__":main()
