"""Download 26 CFR 1.401(a)(9)-9 from the eCFR API and record its date and SHA-256 in source/source.json.

    python scripts/fetch_source.py               # newest text the eCFR has
    python scripts/fetch_source.py 2026-12-09    # the text as of a date
    python scripts/fetch_source.py --check       # compare the live text with the saved copy, write nothing

Then run scripts/build.py and the tests. Standard library only.
"""
import gzip
import hashlib
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://www.ecfr.gov/api/versioner/v1"
SECTION = "1.401(a)(9)-9"
XML = ROOT / "source/ecfr-26cfr-1.401a9-9.xml"
META = ROOT / "source/source.json"


def get(url):
    """The API only answers compressed requests, and answers 503 when it is busy."""
    request = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "rmd-life-expectancy-tables"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = response.read()
                return gzip.decompress(body) if response.headers.get("Content-Encoding") == "gzip" else body
        except (urllib.error.URLError, TimeoutError) as error:
            if getattr(error, "code", 503) not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            time.sleep(15 * (attempt + 1))


def main(args):
    check = "--check" in args
    dates = [a for a in args if not a.startswith("--")]
    if dates:
        date = dates[0]
    else:
        titles = json.loads(get(f"{API}/titles.json"))["titles"]
        date = next(t["up_to_date_as_of"] for t in titles if t["number"] == 26)
    url = f"{API}/full/{date}/title-26.xml?part=1&section={SECTION}"
    body = get(url)
    if SECTION.encode() not in body or b"</TABLE>" not in body:
        sys.exit("The reply does not contain the regulation tables; nothing was saved.")
    digest = hashlib.sha256(body).hexdigest()
    saved = json.loads(META.read_text(encoding="utf-8"))
    if check:
        same = digest == saved["regulation"]["sha256"]
        print(f"eCFR text as of {date}: {'unchanged' if same else 'CHANGED'} ({digest})")
        sys.exit(0 if same else 1)
    XML.write_bytes(body)
    saved["regulation"].update(url=url, as_of=date, sha256=digest)
    META.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"saved {XML.name}, as of {date}, sha256 {digest}")


if __name__ == "__main__":
    main(sys.argv[1:])
