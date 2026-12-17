"""Cache legislation, provision and amendment files from one Lex export."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time
from urllib.request import urlopen

BASE = "https://lexdownloads.blob.core.windows.net/downloads/latest/"
DATA = Path("data")


def download(item):
    name = item["name"]
    path = DATA / name
    if path.is_file() and path.stat().st_size == item["bytes"]:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    for attempt in range(4):
        try:
            with urlopen(BASE + name, timeout=90) as response, tmp.open("wb") as out:
                while chunk := response.read(1024 * 1024):
                    out.write(chunk)
            if tmp.stat().st_size != item["bytes"]:
                raise ValueError(f"Size mismatch for {name}. Check export date.")
            tmp.replace(path)
            return
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def main():
    DATA.mkdir(exist_ok=True)
    with urlopen(BASE + "manifest.json", timeout=30) as response:
        manifest = json.load(response)
    index = DATA / "manifest.json"
    if index.exists() and json.loads(index.read_text()) != manifest:
        raise SystemExit("Lex export changed. Move data/ aside before refreshing.")
    index.write_text(json.dumps(manifest, indent=2))
    files = [item for key in ("legislation", "legislation_section", "amendment")
             for item in manifest["collections"][key]["files"]]
    with ThreadPoolExecutor(6) as pool:
        for count, _ in enumerate(pool.map(download, files), 1):
            if count % 100 == 0 or count == len(files):
                print(f"{count}/{len(files)}", flush=True)


if __name__ == "__main__":
    main()
