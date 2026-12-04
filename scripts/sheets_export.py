"""Mirrors synced publications into a Google Sheet for human browsing/editing.

Optional: only runs if GOOGLE_SHEET_ID and a service account credential are
configured. Missing config is not an error -- it just means Sheets export is
skipped (e.g. on a local dev machine that only cares about the JSON file).

Credentials can come from either:
  - GOOGLE_SERVICE_ACCOUNT_JSON: the service account key file contents, as a
    JSON string (how it's normally supplied via a GitHub Actions secret).
  - GOOGLE_SERVICE_ACCOUNT_FILE: a path to the service account key file.

The target sheet/tab must already exist and be shared with the service
account's email (Editor access) -- this script does not create either.
"""
import json
import os
import urllib.parse

SHEET_TAB = os.environ.get("GOOGLE_SHEET_TAB", "Publications")
COLUMNS = (
    "id", "year", "title", "journal", "volume", "issue", "pages", "articleNumber",
    "type", "doi", "doiUrl", "citations", "quartile", "quartileYear", "citeScore",
    "citeScorePercentile", "authors", "matchedStaff", "authorRoles", "matchedStaffGroups",
    "internationalCoauthor", "affiliationCountries", "sdgs", "status", "affiliation",
    "apaCitation",
)
ROLE_LABELS = {
    "first_author": "First author",
    "corresponding_author": "Corresponding author",
    "co_author": "Co-author",
}


def _doi_url(doi):
    # Keep the same characters unescaped as encodeURIComponent in app.js.
    if not doi:
        return ""
    return "https://doi.org/" + urllib.parse.quote(str(doi).strip(), safe="/!*'()")


def _apa_author(name):
    """Scopus indexed names look like "Ma Y.H."; APA wants "Ma, Y. H."."""
    name = str(name or "").strip()
    if " " not in name:
        return name
    surname, raw_initials = name.rsplit(" ", 1)
    initials = " ".join(f"{part.strip()}." for part in raw_initials.split(".") if part.strip())
    return f"{surname}, {initials}" if initials else surname


def _apa_author_list(authors):
    names = [n for n in (_apa_author(a) for a in authors or []) if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return f"{', '.join(names[:-1])}, & {names[-1]}"
    return f"{', '.join(names[:19])}, . . . {names[-1]}"


# Same rules as formatApaCitation in app.js (plain text; Sheets cells carry no italics).
def _apa_citation(publication):
    year = f"({publication['year']})." if publication.get("year") else "(n.d.)."
    title = f"{str(publication['title']).rstrip('.')}." if publication.get("title") else ""

    source = publication.get("journal") or ""
    if publication.get("volume"):
        source += f", {publication['volume']}"
        if publication.get("issue"):
            source += f"({publication['issue']})"
    if publication.get("pages"):
        source += f", {str(publication['pages']).replace('-', '–', 1)}"
    elif publication.get("articleNumber"):
        source += f", Article {publication['articleNumber']}"
    source = f"{source}." if source else ""

    parts = [_apa_author_list(publication.get("authors")), year, title, source, _doi_url(publication.get("doi"))]
    return " ".join(part for part in parts if part)


def _row_for(publication):
    roles = publication.get("matchedStaffRoles") or {}
    countries = publication.get("affiliationCountries") or []
    return [
        publication.get("id", ""),
        publication.get("year", ""),
        publication.get("title", ""),
        publication.get("journal", ""),
        publication.get("volume", ""),
        publication.get("issue", ""),
        publication.get("pages", ""),
        publication.get("articleNumber", ""),
        publication.get("type", ""),
        publication.get("doi", ""),
        _doi_url(publication.get("doi")),
        publication.get("citations", 0),
        publication.get("quartile", ""),
        publication.get("quartileYear", ""),
        publication.get("citeScore", ""),
        publication.get("citeScorePercentile", ""),
        "; ".join(publication.get("authors", []) or []),
        "; ".join(publication.get("matchedStaff", []) or []),
        "; ".join(f"{name}: {ROLE_LABELS.get(role, role)}" for name, role in roles.items()),
        "; ".join(sorted(set((publication.get("matchedStaffGroups") or {}).values()))),
        ("yes" if any(str(c).lower() != "thailand" for c in countries) else "no") if countries else "",
        "; ".join(countries),
        "; ".join(sdg.get("code", "") for sdg in publication.get("sdgs", []) or [] if isinstance(sdg, dict)),
        publication.get("status", ""),
        publication.get("affiliation", ""),
        _apa_citation(publication),
    ]


def _load_credentials():
    from google.oauth2.service_account import Credentials

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    raw_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if raw_json:
        return Credentials.from_service_account_info(json.loads(raw_json), scopes=scopes)

    key_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if key_file:
        return Credentials.from_service_account_file(key_file, scopes=scopes)

    return None


def export_publications(publications):
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not sheet_id:
        print("GOOGLE_SHEET_ID not set -- skipping Google Sheets export")
        return

    credentials = _load_credentials()
    if not credentials:
        print("No Google service account credentials configured -- skipping Google Sheets export")
        return

    from googleapiclient.discovery import build

    service = build("sheets", "v4", credentials=credentials)
    sorted_publications = sorted(
        publications, key=lambda item: (item.get("year", 0), item.get("citations", 0)), reverse=True
    )
    rows = [list(COLUMNS)] + [_row_for(publication) for publication in sorted_publications]

    service.spreadsheets().values().clear(
        spreadsheetId=sheet_id, range=SHEET_TAB
    ).execute()
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=f"{SHEET_TAB}!A1",
        valueInputOption="RAW",
        body={"values": rows},
    ).execute()
    print(f"Exported {len(sorted_publications)} publications to Google Sheet {sheet_id} ({SHEET_TAB})")
