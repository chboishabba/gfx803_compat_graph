#!/usr/bin/env python3
"""Read-only runtime file provenance; no HIP initialization."""
import hashlib
from pathlib import Path

FAMILIES=("libamdhip64.so","libhsa-runtime64.so","libtorch_hip.so")
def file_identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        import os
        a=os.fstat(f.fileno())
        for block in iter(lambda:f.read(1048576),b""):h.update(block)
        b=os.fstat(f.fileno())
    if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns):
        raise ValueError("file changed during hashing")
    return dict(path=str(Path(path).resolve()),sha256=h.hexdigest(),
                inode=a.st_ino,device=a.st_dev,size=a.st_size)

def mapped_identity(lines):
    result={}
    for line in lines:
        parts=line.split(None,5)
        if len(parts)!=6:continue
        path=parts[5]
        names=[x for x in FAMILIES if Path(path).name.startswith(x)]
        if not names:continue
        if path.endswith(" (deleted)") or not path.startswith("/"):
            raise ValueError("unverifiable mapped library")
        name=names[0]
        identity=file_identity(path)
        # Check file matches mapped inode and device, not just pathname.
        import os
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
