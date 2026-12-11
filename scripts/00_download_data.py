"""Download and verify the eight public CIC-IDS2017 MachineLearningCVE CSVs.

No Hugging Face account or token is required. The mirror revision and the
published file sizes and SHA-256 digests are pinned for reproducibility.
"""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPException
from pathlib import Path
import time
from urllib.request import Request, urlopen

from socalert.config import RAW_DIR


REPO = "c01dsnap/CIC-IDS2017"
REVISION = "4e9edfa727f800b6f595bc2ee7420527156562b2"
FILES = {
    "Monday-WorkingHours.pcap_ISCX.csv": (176927918, "852c4beb34eda186f32561fa79df7a0747e92e1a6535b01270820dd9ffe17f34"),
    "Tuesday-WorkingHours.pcap_ISCX.csv": (135078995, "52b8692ae8c7d2ed04671fe2b98335693c0a92c7ab157d8c8b534d6523080851"),
    "Wednesday-workingHours.pcap_ISCX.csv": (225166395, "893c27dc968bf7a8adef1689f90be55ca4a4dc3088fb63d6ff247ac56856df2a"),
    "Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv": (52023263, "d67066211fb1689c78406f1506f4c44704ecb92088353d5c96d96d6474eb819d"),
    "Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv": (83102436, "6bcda3857c2504676034e3ea57762d38393cc734cb377a726bd5cb153961b1b5"),
    "Friday-WorkingHours-Morning.pcap_ISCX.csv": (58316725, "53a41c24d570ea83b7ac55b2e94df94e7a8216aeb80a2af0246b6bc8bb543000"),
    "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv": (76906168, "ca1824c51bfbb7b3c72290a11be04366ba8815878c6a1cc5c44cb1cee269e99b"),
    "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv": (77123859, "6ff1580f5f81c0ae28a26f7631721018577f5f7c5e0feac28b795fcfe7b411ee"),
}


def verified(path: Path, size: int, digest: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    sha = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            sha.update(chunk)
    return sha.hexdigest() == digest


def download(name: str) -> None:
    size, digest = FILES[name]
    target = RAW_DIR / name
    partial = target.with_suffix(target.suffix + ".part")
    if verified(target, size, digest):
        print(f"Verified existing: {name}", flush=True)
        return
    if target.exists():
        raise ValueError(f"Existing file has unexpected size/hash: {target}")

    url = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{name}?download=true"
    for attempt in range(1, 5):
        try:
            if verified(partial, size, digest):
                partial.replace(target)
                print(f"Verified: {name}", flush=True)
                return
            offset = partial.stat().st_size if partial.exists() else 0
            if offset >= size:
                offset = 0
            headers = {"Range": f"bytes={offset}-"} if offset else {}
            with urlopen(Request(url, headers=headers), timeout=90) as response:
                resumed = offset > 0 and response.status == 206
                if resumed and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                    raise ValueError("Unexpected Content-Range")
                with partial.open("ab" if resumed else "wb") as out:
                    while chunk := response.read(1024 * 1024):
                        out.write(chunk)
            if not verified(partial, size, digest):
                raise ValueError(f"Downloaded file did not match pinned size/hash: {name}")
            partial.replace(target)
            print(f"Verified: {name} ({size / 1024**2:.1f} MiB)", flush=True)
            return
        except (OSError, HTTPException, ValueError) as exc:
            if attempt == 4:
                raise
            print(f"Retry {attempt}/3: {name}: {type(exc).__name__}", flush=True)
            time.sleep(2**attempt)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading pinned CIC-IDS2017 snapshot ({len(FILES)} files)", flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(download, FILES))
    print(f"All {len(FILES)} files verified by SHA-256.", flush=True)


if __name__ == "__main__":
    main()
