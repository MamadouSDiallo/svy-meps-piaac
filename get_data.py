"""Download the MEPS 2023 and PIAAC 2023 U.S. public-use files into data/."""

import io
import sys
import urllib.request
import zipfile
from pathlib import Path

DATA = Path(__file__).parent / "data"

MEPS = {
    "h251": "full-year consolidated",
    "h248a": "prescribed medicines",
    "h248b": "dental visits",
    "h248c": "other medical expenses",
    "h248d": "hospital inpatient stays",
    "h248e": "emergency room visits",
    "h248f": "outpatient visits",
    "h248g": "office-based visits",
    "h248h": "home health",
}

# (description, source URL, where it goes, file to take from the zip or None)
FILES = [
    *(
        (f"MEPS {name}, {label}", f"https://meps.ahrq.gov/data_files/pufs/{name}/{name}dta.zip", DATA / "meps" / f"{name}.dta", f"{name}.dta")
        for name, label in MEPS.items()
    ),
    ("PIAAC 2023, U.S.", "https://webfs.oecd.org/piaac/cy2-puf-data/CSV/prgusap2.csv", DATA / "piaac" / "prgusap2.csv", None),
]


def fetch(url, path, member):
    with urllib.request.urlopen(url, timeout=300) as response:
        content = response.read()
    if member:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            content = archive.read(member)
    # Write then rename, so an interrupted download never leaves a file that looks complete.
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(content)
    partial.replace(path)


def main():
    failed = []
    for label, url, path, member in FILES:
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"{label}: ", end="", flush=True)
        if path.exists():
            print("already there")
            continue
        try:
            fetch(url, path, member)
        except Exception as error:
            print(f"failed ({error})")
            failed.append(url)
            continue
        print(f"downloaded, {path.stat().st_size / 1e6:.0f} MB")

    if failed:
        print("\nRun this script again, or download these by hand into data/meps or data/piaac (unzip the MEPS files):")
        print("\n".join(f"  {url}" for url in failed))
        sys.exit(1)
    print(f"\nAll {len(FILES)} files are in {DATA}.")


if __name__ == "__main__":
    main()
