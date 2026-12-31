"""
Mock of the SSD SOAP service (open_inwoner.ssd), backing "Mijn uitkeringen".

Dispatches on the URL path each operation posts to (see
SSDBaseClient.templated_request() in src/open_inwoner/ssd/client.py). Every BSN
has reports, except NO_REPORTS_BSN, which gets the "niets gevonden" answer, so
the menu item hidden for users without reports can be tried out. Response bodies
are the fixtures the Python unit tests use (src/open_inwoner/ssd/tests/files/),
mounted read-only by docker/docker-compose.ssd-mock.yml. The requested BSN and
year (or month) are filled in on the way out; names and amounts stay as they are
in the fixtures, except that the jaaropgave of odd years has belaste alimentatie.
"""

import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FILES = Path("/fixtures")
NO_REPORTS_BSN = b"458702390"
# belaste alimentatie in the jaaropgave of odd years, even years have none
ALIMENTATIE = b"1200"

# path: (response with reports, response without)
OPERATIONS = {
    "/JaarOpgaveClient-v0400": (
        "jaaropgave_response.xml",
        "jaaropgave_empty_body.xml",
    ),
    "/UitkeringsSpecificatieClient-v0600": (
        "uitkering_response_basic.xml",
        "uitkering_empty_body.xml",
    ),
}


def _requested(tag: bytes, digits: int, request: bytes) -> bytes | None:
    match = re.search(rb"<%b>(\d{%d})</%b>" % (tag, digits, tag), request)
    return match[1] if match else None


def _personalize(response: bytes, request: bytes) -> bytes:
    """Replace the BSN and period of the fixture with the requested ones."""
    if bsn := _requested(b"BurgerServiceNr", 9, request):
        response = re.sub(rb"(<BurgerServiceNr>)\d+", lambda m: m[1] + bsn, response)

    if year := _requested(b"Dienstjaar", 4, request):
        if fixture_year := _requested(b"Dienstjaar", 4, response):
            # shift rather than overwrite: one of the dates is in the next year
            shift = int(year) - int(fixture_year)
            response = re.sub(
                rb"(<(?:Dienstjaar|AangiftePeriode(?:Van|Tot)|Ingangsdatum)>)(\d{4})",
                lambda m: m[1] + b"%04d" % (int(m[2]) + shift),
                response,
            )

        if int(year) % 2:
            # the fixture has 0, for which the jaaropgave leaves out the field
            response = re.sub(
                rb"(<BelasteAlimentatie>.*?<WaardeBedrag>)\d+",
                lambda m: m[1] + ALIMENTATIE,
                response,
                flags=re.DOTALL,
            )

    if period := _requested(b"Periodenummer", 6, request):
        response = re.sub(
            rb"(<(?:Periodenummer|Betrekkingsperiode|DatumBetaald)>)\d{6}",
            lambda m: m[1] + period,
            response,
        )

    return response


class Handler(BaseHTTPRequestHandler):
    def _respond(self, status: int, body: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802 (name set by BaseHTTPRequestHandler)
        if (files := OPERATIONS.get(self.path)) is None:
            return self._respond(404)
        request = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        with_reports, without = files
        name = without if NO_REPORTS_BSN in request else with_reports
        self._respond(200, _personalize((FILES / name).read_bytes(), request))

    def do_GET(self):  # noqa: N802 (name set by BaseHTTPRequestHandler)
        # for the healthcheck
        self._respond(200 if self.path in OPERATIONS else 404)


if __name__ == "__main__":
    ThreadingHTTPServer(("", 80), Handler).serve_forever()
