#!/usr/bin/env python3
"""Check that every cited work exists and matches its BibTeX entry.

    python3 check_citations.py paper/paper.md paper/refs.bib [-o citations.json]

Each cited entry is looked up by DOI (Crossref, then DataCite, then OpenAlex),
else arXiv id, else HAL id, else IACR Cryptology ePrint id, else title
(OpenAlex), and the title, first author and year are compared. Exit 0: all
verified. Exit 1: a citation is missing or does not match. Exit 2: something could
not be checked (no network, rate limit, or a work these services do not index);
verify those by hand. Sends only the cited works' identifiers and titles.
Passing says a work exists, not that it supports the sentence citing it.
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from paperlib import cite_keys, parse_bib

AGENT = {"User-Agent": "academic-paper-skill/1.0"}


class Unavailable(Exception):
    """The service could not answer; says nothing about the citation."""


def get(url: str) -> bytes | None:
    """Body, or None for "no such record"."""
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers=AGENT)
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if error.code not in (429, 500, 502, 503) or attempt == 2:
                raise Unavailable(f"HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == 2:
                raise Unavailable(str(error)) from None
        time.sleep(3 * (attempt + 1))
    raise Unavailable("no answer")


def plain(text: str) -> str:
    text = re.sub(r"\\[A-Za-z]+|\\.|<[^>]+>", "", html.unescape(text))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def arxiv_id(entry: dict[str, str]) -> str | None:
    for field in ("eprint", "arxiv", "url", "journal", "note"):
        match = re.search(r"(?<![\d.])(\d{4}\.\d{4,5})(v\d+)?(?![\d.])", entry.get(field, ""))
        if match and (field in ("eprint", "arxiv") or "arxiv" in entry.get(field, "").lower()):
            return match[1]
    return None


def hal_id(entry: dict[str, str]) -> str | None:
    for field in ("hal_id", "halid", "eprint", "url", "journal", "howpublished", "note"):
        match = re.search(r"\b(hal-\d{7,9})(?:v\d+)?\b", entry.get(field, ""), re.I)
        if match:
            return match[1].lower()
    return None


def iacr_id(entry: dict[str, str]) -> str | None:
    hint = " ".join(entry.get(f, "") for f in ("eprinttype", "archiveprefix", "journal", "howpublished", "note", "url")).lower()
    is_iacr = any(tok in hint for tok in ("eprint.iacr.org", "iacr", "cryptology eprint"))
    for field in ("eprint", "url", "howpublished", "note"):
        value = entry.get(field, "")
        match = re.search(r"(?<![\d.])(\d{4}/\d{3,5})(?!\d)", value)
        if match and (is_iacr or "eprint.iacr.org" in value.lower()):
            return match[1]
    return None


def _meta_values(page: str, name: str) -> list[str]:
    values = []
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(rf"""\bname\s*=\s*["']{re.escape(name)}["']""", tag, re.I):
            content = re.search(r"""\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag, re.I)
            if content:
                values.append(html.unescape(content[1] if content[1] is not None else content[2]).strip())
    return values


def from_datacite(payload: dict) -> dict | None:
    attrs = (payload.get("data") or {}).get("attributes") or {}
    titles = attrs.get("titles") or []
    title = (titles[0].get("title") or "").strip() if titles else ""
    if not title:
        return None
    authors = []
    for creator in attrs.get("creators") or []:
        family = (creator.get("familyName") or "").strip()
        if not family:
            raw = (creator.get("name") or "").strip()
            family = (raw.split(",")[0] if "," in raw else (raw.split() or [""])[-1]).strip()
        if family:
            authors.append(family)
    year = attrs.get("publicationYear")
    return {"title": title, "authors": authors, "year": int(year) if year else None, "source": "datacite"}


def from_hal(doc: dict) -> dict | None:
    titles = doc.get("title_s") or []
    title = titles[0] if isinstance(titles, list) and titles else (titles if isinstance(titles, str) else "")
    if not title:
        return None
    raw_authors = doc.get("authFullName_s") or []
    authors = [a.split()[-1] for a in raw_authors if a and a.split()]
    year = doc.get("producedDateY_i")
    return {"title": title, "authors": authors, "year": int(year) if year else None, "source": "hal"}


def from_iacr(page: str) -> dict | None:
    titles = _meta_values(page, "citation_title")
    if not titles or not titles[0]:
        return None
    authors = [a.split()[-1] for a in _meta_values(page, "citation_author") if a.split()]
    dates = _meta_values(page, "citation_publication_date")
    year_match = re.search(r"\b(\d{4})\b", dates[0]) if dates else None
    return {"title": titles[0], "authors": authors,
            "year": int(year_match[1]) if year_match else None, "source": "iacr"}


def lookup(entry: dict[str, str]) -> dict | None:
    """The record the services hold for this entry: {title, authors, year, source}."""
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", entry.get("doi", "").strip())
    if doi and not doi.lower().startswith("10.48550/"):
        encoded = urllib.parse.quote(doi, safe="/")
        body = get("https://api.crossref.org/works/" + encoded)
        if body is not None:
            work = json.loads(body)["message"]
            date = work.get("issued", {}).get("date-parts", [[None]])[0]
            return {"title": " ".join(work.get("title", [""])[:1] + work.get("subtitle", [])[:1]),
                    "authors": [a.get("family", a.get("name", "")) for a in work.get("author", [])],
                    "year": date[0], "source": "crossref"}
        body = get("https://api.datacite.org/dois/" + encoded)
        if body is not None:
            record = from_datacite(json.loads(body))
            if record is not None:
                return record
        body = get("https://api.openalex.org/works/doi:" + encoded)
        return from_openalex(json.loads(body)) if body else None
    if ident := arxiv_id(entry):
        body = get("https://export.arxiv.org/api/query?id_list=" + ident)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        found = ET.fromstring(body).find("a:entry", ns) if body else None
        if found is None or found.find("a:title", ns) is None \
                or found.findtext("a:title", "", ns) == "Error":
            return None
        return {"title": found.findtext("a:title", "", ns),
                "authors": [a.findtext("a:name", "", ns).split()[-1]
                            for a in found.findall("a:author", ns)],
                "year": int(found.findtext("a:published", "0", ns)[:4]), "source": "arxiv"}
    if ident := hal_id(entry):
        params = urllib.parse.urlencode({
            "q": f"halId_s:{ident}",
            "wt": "json",
            "fl": "halId_s,title_s,authFullName_s,producedDateY_i",
        })
        body = get("https://api.archives-ouvertes.fr/search/?" + params)
        docs = json.loads(body).get("response", {}).get("docs", []) if body else []
        return from_hal(docs[0]) if docs else None
    if ident := iacr_id(entry):
        body = get(f"https://eprint.iacr.org/{ident}")
        return from_iacr(body.decode("utf-8", errors="replace")) if body else None
    query = urllib.parse.quote(plain(entry.get("title", "")))
    body = get(f"https://api.openalex.org/works?per-page=5&filter=title.search:{query}")
    results = json.loads(body)["results"] if body else []
    works = [from_openalex(w) for w in results]
    return max(works, key=lambda w: similarity(entry, w), default=None)


def from_openalex(work: dict) -> dict:
    return {"title": work.get("title") or "",
            "authors": [a["author"]["display_name"].split()[-1]
                        for a in work.get("authorships", [])],
            "year": work.get("publication_year"), "source": "openalex"}


def similarity(entry: dict[str, str], record: dict) -> float:
    return difflib.SequenceMatcher(None, plain(entry.get("title", "")),
                                   plain(record["title"])).ratio()


def compare(entry: dict[str, str], record: dict | None) -> tuple[str, str]:
    """(status, reason); status is verified, mismatch, missing or unchecked."""
    by_id = bool(entry.get("doi") or arxiv_id(entry) or hal_id(entry) or iacr_id(entry))
    if record is None or (not by_id and similarity(entry, record) < 0.75):
        if by_id:
            return "missing", "no record for this identifier"
        return "unchecked", "no identifier and no matching title found"
    problems = []
    if similarity(entry, record) < 0.9:
        problems.append(f"title is {record['title'].strip()!r}")
    authors = entry.get("author", "")
    year = re.search(r"\d{4}", entry.get("year", ""))
    if authors and record["authors"]:
        first = authors.split(" and ")[0]
        family = first.split(",")[0] if "," in first else (first.split() or [""])[-1]
        ours, theirs = set(plain(family).split()), set(plain(record["authors"][0]).split())
        given = first.split(",", 1)[1] if "," in first else " ".join(first.split()[:-1])
        both = [plain(a).replace(" ", "") for a in (family, given)]
        # Whole words, so "Li" is not "Oliver"; some records glue the two names together.
        if not ours & theirs and "".join(theirs) not in (both[0] + both[1], both[1] + both[0]):
            problems.append(f"first author is {record['authors'][0]}")
    # Preprint and published years differ by one or two; more is a different work.
    if year and record["year"] and abs(int(year[0]) - record["year"]) > 2:
        problems.append(f"year is {record['year']}")
    if problems:
        return "mismatch", f"{record['source']}: " + "; ".join(problems)
    if not (authors and year and record["authors"]):
        return "unchecked", "title found, but author or year is missing to compare"
    return "verified", record["source"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paper", type=Path)
    parser.add_argument("bib", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    entries = parse_bib(args.bib.read_text(encoding="utf-8"))
    results = []
    for key in cite_keys(args.paper.read_text(encoding="utf-8")):
        if key not in entries:
            status, reason = "missing", "cited but not in the .bib file"
        else:
            try:
                status, reason = compare(entries[key], lookup(entries[key]))
            except (Unavailable, ValueError, KeyError, ET.ParseError) as error:
                status, reason = "unchecked", f"service unavailable: {error}"
        results.append({"key": key, "status": status, "reason": reason})
        print(f"{status.upper():10} {key}: {reason}")
        time.sleep(3 if arxiv_id(entries.get(key, {})) else 0.5)  # arXiv asks for 3 s
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    counts = {s: sum(r["status"] == s for r in results)
              for s in ("verified", "mismatch", "missing", "unchecked")}
    print(", ".join(f"{n} {s}" for s, n in counts.items()))
    if not results or counts["mismatch"] or counts["missing"]:
        return 1
    return 2 if counts["unchecked"] else 0


if __name__ == "__main__":
    sys.exit(main())
