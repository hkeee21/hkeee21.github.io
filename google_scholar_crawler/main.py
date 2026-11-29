from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen

from bs4 import BeautifulSoup
from scholarly.author_parser import AuthorParser


class ProfilePages:
    """Load the public profile pages requested by scholarly's author parser."""

    logger = logging.getLogger(__name__)

    def _get_soup(self, path):
        url = urljoin("https://scholar.google.com", path) + "&oe=UTF-8"
        with urlopen(url, timeout=20) as response:
            page = BeautifulSoup(response.read(), "html.parser")
        if not page.select_one("#gsc_prf_in") or not page.select_one("#gsc_rsb_st"):
            raise ValueError("Google Scholar did not return a public author profile with citation statistics")
        return page


def main():
    scholar_id = os.environ["GOOGLE_SCHOLAR_ID"]
    parser = AuthorParser(ProfilePages())
    author = parser.fill(parser.get_author(scholar_id), sections=["basics", "indices", "counts", "publications"])
    if author["scholar_id"] != scholar_id:
        raise ValueError("Google Scholar returned a different author profile")
    author["publications"] = {paper["author_pub_id"]: paper for paper in author["publications"]}
    author["updated"] = datetime.now(timezone.utc).isoformat()
    badge = {"schemaVersion": 1, "label": "citations", "message": str(author["citedby"])}

    results = Path("results")
    results.mkdir(exist_ok=True)
    for filename, data in (("gs_data.json", author), ("gs_data_shieldsio.json", badge)):
        (results / filename).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"Fetched {author['citedby']} citations across {len(author['publications'])} publications")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error::Could not update citations: {type(exc).__name__}: {exc}", flush=True)
        raise
