"""Small labelled test set of Indian wildlife photos from iNaturalist (research grade, open licences).

  uv run python scripts/fetch_india_photos.py     -> data/india_photos/{images/*.jpg, labels.csv}

Observations that mention a camera trap are taken first. Labels are used for testing only, never for training.
"""
import csv
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from urllib3.util.retry import Retry

SPECIES = ["Axis axis", "Rusa unicolor", "Muntiacus vaginalis", "Bos gaurus", "Tetracerus quadricornis",
           "Moschiola indica", "Sus scrofa", "Elephas maximus", "Panthera tigris", "Panthera pardus", "Felis chaus",
           "Prionailurus rubiginosus", "Prionailurus bengalensis", "Cuon alpinus", "Canis aureus", "Melursus ursinus",
           "Viverricula indica", "Paradoxurus hermaphroditus", "Urva vitticolla", "Urva smithii", "Hystrix indica",
           "Lepus nigricollis", "Macaca radiata", "Macaca silenus", "Semnopithecus johnii", "Nilgiritragus hylocrius",
           "Martes gwatkinsii", "Mellivora capensis", "Ratufa indica", "Pavo cristatus", "Gallus sonneratii"]
OUT = Path(__file__).resolve().parent.parent / "data/india_photos"
UA = {"User-Agent": "biodiversity-test-set/1.0"}
NET = requests.Session()
NET.headers.update(UA)
NET.mount("https://", requests.adapters.HTTPAdapter(
    max_retries=Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503])))
API = "https://api.inaturalist.org/v1/observations"


def find(name, n=9):
    rows, users = [], {}
    for extra in ({"q": "camera trap"}, {}):
        p = dict(taxon_name=name, place_id=6681, quality_grade="research", photo_license="cc0,cc-by,cc-by-nc",
                 per_page=60, order_by="id", **extra)
        r = NET.get(API, params=p, timeout=30)
        r.raise_for_status()
        for o in r.json()["results"]:
            u = o["user"]["id"]
            if len(rows) < n and users.get(u, 0) < 2 and o["photos"] and all(o["id"] != x["id"] for x in rows):
                users[u] = users.get(u, 0) + 1
                ph = o["photos"][0]
                rows.append(dict(id=o["id"], species=name, found_as=o["taxon"]["name"], camera_trap=bool(extra),
                                 url=ph["url"].replace("/square.", "/large."), licence=ph["license_code"],
                                 credit=ph["attribution"], page=o["uri"]))
        time.sleep(1)
    return rows


def save(r):
    f = OUT / "images" / f"{r['id']}.jpg"
    if not f.exists():
        r = NET.get(r["url"], timeout=60)
        r.raise_for_status()
        f.write_bytes(r.content)


if __name__ == "__main__":
    (OUT / "images").mkdir(parents=True, exist_ok=True)
    rows = []
    for s in SPECIES:
        rows += [dict(r, file=f"{r['id']}.jpg") for r in find(s)]
    with open(OUT / "labels.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, rows[0].keys()); w.writeheader(); w.writerows(rows)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(save, rows))
    print(len(rows), "photos,", sum(r["camera_trap"] for r in rows), "mention a camera trap,",
          len({r["species"] for r in rows}), "species")
