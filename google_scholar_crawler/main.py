from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import urlopen

from bs4 import BeautifulSoup
from scholarly.author_parser import AuthorParser


class ProfilePages:
    """Load the public profile pages requested by scholarly's author parser."""

    logger = logging.getLogger(__name__)

    def __init__(self, api_key):
        self.api_key = api_key

    def _get_soup(self, path):
        if self.api_key:
            query = parse_qs(urlsplit(path).query)
            params = {
                "engine": "google_scholar_author",
                "author_id": query["user"][0],
                "hl": "en",
                "num": query["pagesize"][0],
                "start": query.get("cstart", ["0"])[0],
                "output": "html",
                "api_key": self.api_key,
            }
            url = "https://serpapi.com/search?" + urlencode(params)
        else:
            url = urljoin("https://scholar.google.com", path) + "&oe=UTF-8"
        with urlopen(url, timeout=90) as response:
            page = BeautifulSoup(response.read(), "html.parser")
        if not page.select_one("#gsc_prf_in") or not page.select_one("#gsc_rsb_st"):
            raise ValueError("Google Scholar did not return a public author profile with citation statistics")
        return page


def main():
    scholar_id = os.environ["GOOGLE_SCHOLAR_ID"]
    api_key = os.environ.get("SERPAPI_KEY", "").strip()
    if os.environ.get("GITHUB_ACTIONS") == "true" and not api_key:
        raise ValueError("Add the SERPAPI_KEY repository secret, then run Get Citation Data")
    parser = AuthorParser(ProfilePages(api_key))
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
