"""
Mock of the SSD SOAP service (open_inwoner.ssd), backing "Mijn uitkeringen".

Dispatches on the URL path each operation posts to (see
SSDBaseClient.templated_request() in src/open_inwoner/ssd/client.py). Every BSN
has reports, except NO_REPORTS_BSN, which gets the "niets gevonden" answer, so
the menu item hidden for users without reports can be tried out. Response bodies
are the fixtures the Python unit tests use (src/open_inwoner/ssd/tests/files/),
mounted read-only by docker/docker-compose.ssd-mock.yml.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FILES = Path("/fixtures")
NO_REPORTS_BSN = b"458702390"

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
        self._respond(200, (FILES / name).read_bytes())

    def do_GET(self):  # noqa: N802 (name set by BaseHTTPRequestHandler)
        # for the healthcheck
        self._respond(200 if self.path in OPERATIONS else 404)


if __name__ == "__main__":
    ThreadingHTTPServer(("", 80), Handler).serve_forever()
