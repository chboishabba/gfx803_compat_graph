"""Operator-started bounded independent AMDGPU devcoredump preservation.

No GPU workload, reset, sysfs write, acknowledgement, or journal clearing.
Capture local first; do not depend on network storage during a hang.
"""
import argparse,hashlib,json,os,re,subprocess,time,uuid
from pathlib import Path

def durable(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def record(path,row):
    durable(path,json.dumps(row,sort_keys=True,allow_nan=False).encode())

def capture(data,out,max_mib,seconds):
    # A distinct bounded child reads the device payload once, before journal.
    # Read one extra MiB to detect truncation. Do not write the sysfs node.
    raw=out/"amdgpu-devcoredump.bin"
    err=out/"copy.stderr"
    result=dict(path=str(data),copy_complete=False,copy_timeout=False)
    try:
        with raw.open("xb") as f,err.open("xb") as e:
            try:
                q=subprocess.run(["dd","if="+str(data),"bs=1M","count="+str(max_mib+1),
                    "iflag=fullblock","status=none"],stdout=f,stderr=e,timeout=seconds)
                result["returncode"]=q.returncode
            except subprocess.TimeoutExpired:result["copy_timeout"]=True
            f.flush();os.fsync(f.fileno())
        size=raw.stat().st_size
        with raw.open("rb") as f:result["sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
        result.update(bytes=size,copy_complete=result.get("returncode")==0 and 0<size<=max_mib*2**20)
    except OSError as exc:result["error"]=repr(exc)
    record(out/"capture.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bdf",required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--seconds",type=int,required=True);p.add_argument("--max-mib",type=int,default=64)
    a=p.parse_args()
    if (not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]",a.bdf)
            or not 10<=a.seconds<=3600 or not 1<=a.max_mib<=256):
        p.error("explicit bounded PCI capture")
    device=Path("/sys/bus/pci/devices")/a.bdf
    if (device/"driver").resolve(strict=True).name!="amdgpu":raise ValueError("AMDGPU device required")
    data=device/"devcoredump"/"data"
    if data.exists():raise ValueError("preexisting dump: archive separately before diagnostic")
    out=a.output.resolve(strict=True)/("devcoredump-"+uuid.uuid4().hex);out.mkdir(mode=0o700)
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    start=time.monotonic_ns()
    record(out/"ready.json",dict(boot_id=boot,bdf=a.bdf,started_ns=start,seconds=a.seconds,
        path=str(data),gpu_commands=0,recovery_admitted=False))
    deadline=time.monotonic()+a.seconds
    while time.monotonic()<deadline:
        if data.exists():
            result=capture(data,out,a.max_mib,10)
            try:
                q=subprocess.run(["journalctl","-k","--boot",boot,"--since","5 minutes ago","--no-pager"],
                    capture_output=True,timeout=15)
                durable(out/"kernel-journal.txt",q.stdout)
                record(out/"journal.json",dict(returncode=q.returncode))
            except (OSError,subprocess.TimeoutExpired) as exc:record(out/"journal.json",dict(error=repr(exc)))
            return 0 if result["copy_complete"] else 2
        time.sleep(.2)
    record(out/"end.json",dict(boot_id=boot,ended_ns=time.monotonic_ns(),dump_observed=False,
        physical_recovery_certified=False))
    return 0

if __name__=="__main__":raise SystemExit(main())
