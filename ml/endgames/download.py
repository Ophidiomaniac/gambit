"""Install checksum-verified 3–5 piece Syzygy tables outside the repository."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import os
from pathlib import Path
import re
import shutil
import time
from urllib.request import urlopen

BASE = "https://tablebase.lichess.ovh/tables/standard"
MANIFEST_HASH = "eb2e5b762c9c7e329423f13ce9be4efee9bbc0dd9a943904e2dac7039cfb1580"
NAME = re.compile(r"[KQRBNP]+v[KQRBNP]+\.rtb[wz]")


def manifest():
    with urlopen(BASE + "/sha256", timeout=30) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Checksum manifest exceeds size limit")
    lines = []
    for line in raw.decode("ascii").splitlines():
        parts = line.split()
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            continue
        digest, name = parts
        if NAME.fullmatch(name) and len(name.split(".")[0].replace("v", "")) <= 5:
            lines.append(f"{digest}  {name}")
    canonical = ("\n".join(sorted(lines)) + "\n").encode()
    if len(lines) != 290 or hashlib.sha256(canonical).hexdigest() != MANIFEST_HASH:
        raise ValueError("The published checksum manifest differs from the pinned manifest")
    return {line.split()[1]: line.split()[0] for line in lines}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def install_file(directory, name, expected):
    target = directory / name
    if target.is_file() and digest(target) == expected:
        return name
    partial = directory / (name + ".part")
    folder = "3-4-5-wdl" if name.endswith(".rtbw") else "3-4-5-dtz"
    for attempt in range(3):
        try:
            h, size = hashlib.sha256(), 0
            with urlopen(f"{BASE}/{folder}/{name}", timeout=90) as response, partial.open("wb") as out:
                while block := response.read(1024 * 1024):
                    size += len(block)
                    if size > 64 * 1024 * 1024:
                        raise ValueError("Table exceeds expected size")
                    h.update(block)
                    out.write(block)
            if h.hexdigest() != expected:
                raise ValueError("Table checksum mismatch")
            partial.replace(target)
            return name
        except (OSError, ValueError):
            partial.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default=os.environ.get("SYZYGY_PATH", "/assets/Tablebases/Syzygy"))
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    args = parser.parse_args()
    directory = Path(args.directory).resolve()
    # A container mount or another external location must be explicitly configured.
    if directory == Path("/app") or Path("/app") in directory.parents:
        parser.error("Tablebases must be stored outside the application directory")
    directory.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(directory).free < 2_000_000_000:
        parser.error("At least 2 GB of free space is required")
    files = manifest()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(install_file, directory, n, d) for n, d in files.items()]
        for i, future in enumerate(as_completed(futures), 1):
            future.result()
            if i % 25 == 0 or i == len(files):
                print(f"Verified {i}/{len(files)} tables", flush=True)
    (directory / ".verified-345").write_text(MANIFEST_HASH + "\n", encoding="ascii")
    print(f"Installed verified tables in {directory}")


if __name__ == "__main__":
    main()
