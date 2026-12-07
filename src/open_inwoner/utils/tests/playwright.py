import os
import zipfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.files.base import ContentFile
from django.urls import reverse

from furl import furl
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    Route,
    expect,
    sync_playwright,
)

from open_inwoner.accounts.models import User
from open_inwoner.configurations.choices import CustomFontName
from open_inwoner.utils.files import OverwriteStorage
from open_inwoner.utils.test import temp_media_root

_REPO_ROOT = Path(__file__).parents[4]
PLAYWRIGHT_TRACE_DIR = os.environ.get(
    "PLAYWRIGHT_TRACE_DIR", str(_REPO_ROOT / "test-results")
)

BROWSER_DRIVERS = {
    # keys for the E2E_DRIVER environment variable (likely from test matrix)
    "chromium": lambda p: p.chromium.launch(),
    "firefox": lambda p: p.firefox.launch(),
    "webkit": lambda p: p.webkit.launch(),
    "msedge": lambda p: p.chromium.launch(channel="msedge"),
    # MORE here, with interesting launch options
}
BROWSER_DEFAULT = "chromium"

# reports violations of the Content Security Policy back to the test
CSP_VIOLATION_LISTENER = """
document.addEventListener("securitypolicyviolation", (event) => {
    window.reportCSPViolation({
        directive: event.effectiveDirective,
        blockedURI: event.blockedURI,
        documentURI: event.documentURI,
        source: `${event.sourceFile}:${event.lineNumber}:${event.columnNumber}`,
        // inline violations are dispatched at the offending element
        element: event.target.outerHTML?.slice(0, 200) ?? "",
        hasStyleAttribute: event.target.hasAttribute?.("style") ?? false,
    });
});
"""


# prefix of the errors for invalid web component props (WebComponentPropsError)
WEB_COMPONENT_PROPS_ERROR_PREFIX = "[web-component:"


def get_driver_name() -> str:
    return os.environ.get("E2E_DRIVER", BROWSER_DEFAULT)


def merge_traces(traces: list[Path], target: Path) -> None:
    """
    Combine the traces of several browser contexts into a single trace file.

    Playwright records a trace per context. The trace viewer shows all contexts in a
    file on one timeline, if their `trace.*` entries have distinct prefixes. This uses
    the same names as Playwright's own (JavaScript) test runner: `0-trace.trace` etc.
    """
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as merged:
        seen = set()
        for i, trace in enumerate(traces):
            with zipfile.ZipFile(trace) as source:
                for entry in source.namelist():
                    name = f"{i}-{entry}" if entry.startswith("trace.") else entry
                    # contexts share resources, such as the sources of the test
                    if name in seen:
                        continue
                    seen.add(name)
                    merged.writestr(name, source.read(entry))


@temp_media_root()
class PlaywrightSyncLiveServerTestCase(StaticLiveServerTestCase):
    """
    base class for convenient synchronous Playwright in Django

    to help with debugging set the environment variable PWDEBUG=1 or PWDEBUG=console

    to set the browser define E2E_DRIVER environment variable, with a value from the BROWSER_DRIVERS dictionary above.

    a trace is saved automatically for every test to PLAYWRIGHT_TRACE_DIR (default: test-results/ in the
    repository root), which includes all contexts of the test.
    view them with: playwright show-trace <path-to-trace.zip>

    usage:

    from playwright.sync_api import expect

    class MyPageTest(PlaywrightSyncLiveServerTestCase):
        def test_my_page():
            # get a new context for test isolation
            # tracing starts automatically and is saved on tearDown
            context = self.get_context()

            # open a page
            page = context.new_page()

            url = ...
            page.goto(url)

            # or more convenient:
            page.goto(self.live_url(path))
            page.goto(self.live_reverse("myapp:someobject_details", kwargs={"object_id": obj.id}, params={"query": "my keyword")))

            # do your things
            expect(page).to_have_title("Awesome title")
            ...

        def test_with_bsn_login():
            user = UserFactory.create(bsn="123456782")

            user_state = self.get_user_bsn_login_state(user)

            # user_state now has the cookies (etc) for the logged-in user and can be (re)used to get new contexts
            context = self.get_context(storage_state=user_state)
            ...

    tests fail when the Content Security Policy blocks anything in a context from
    get_context(), set allow_csp_violations = True on the test case to allow it, or
    list the scripts whose violations are known to be harmless in
    ignored_csp_violation_sources.
    """

    playwright: Playwright
    browser: Browser

    allow_csp_violations = False
    # The CMS toolbar is shown to staff users on every page. Its jQuery probes for
    # inline event handler support, and its pointer events polyfill adds a <style>
    # without nonce, neither of which the toolbar needs to work.
    ignored_csp_violation_sources: tuple[str, ...] = ("/static/cms/js/",)

    _old_async_unsafe: str
    _traced_contexts: list[tuple[str, BrowserContext]]
    _csp_violations: list[dict[str, str]]

    @classmethod
    def launch_browser(cls, playwright: Playwright) -> Browser:
        launcher = cls.get_browser_launcher()
        return launcher(playwright)

    @classmethod
    def get_browser_launcher(cls) -> Callable[[Playwright], Browser]:
        name = get_driver_name()
        if name in BROWSER_DRIVERS:
            return BROWSER_DRIVERS[name]
        else:
            raise Exception(f"cannot find browser end-2-end driver '{name}'")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # required for playwright cleanup
        cls._old_async_unsafe = os.environ.get("DJANGO_ALLOW_ASYNC_UNSAFE")
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

        cls.playwright = sync_playwright().start()
        cls.browser = cls.launch_browser(cls.playwright)

        # Add custom fonts to media folder to avoid test failures
        storage = OverwriteStorage()
        for font_name, _ in CustomFontName.choices:
            storage.save(
                f"custom_fonts/{font_name}.ttf",
                ContentFile(b"", name=f"{font_name}.ttf"),
            )

    @classmethod
    def tearDownClass(cls):
        if cls._old_async_unsafe is None:
            os.environ.pop("DJANGO_ALLOW_ASYNC_UNSAFE")
        else:
            os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = cls._old_async_unsafe

        super().tearDownClass()

        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        super().setUp()
        self._traced_contexts = []
        self._csp_violations = []
        os.makedirs(PLAYWRIGHT_TRACE_DIR, exist_ok=True)

    def get_context(self, *, name: str = "", **kwargs) -> BrowserContext:
        """
        Create a new browser context with tracing and video recording enabled.

        Use this instead of self.browser.new_context() so that a trace and
        video are automatically saved to PLAYWRIGHT_TRACE_DIR on tearDown.

        A test has a single trace with all of its contexts, but a video per page. Pass
        a `name` in tests with several contexts, to tell their videos apart.
        """
        kwargs.setdefault("record_video_dir", PLAYWRIGHT_TRACE_DIR)
        context = self.browser.new_context(**kwargs)
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        self._traced_contexts.append((name, context))

        # playwright sets attributes on the callback, so it can't be a (bound) method
        context.expose_function(
            "reportCSPViolation",
            lambda violation: self._record_csp_violation(violation),
        )
        context.add_init_script(CSP_VIOLATION_LISTENER)

        return context

    def get_web_component_props_errors(self, page: Page) -> tuple[list[str], list[str]]:
        """
        Return the errors for invalid web component props on the page, as
        (thrown, logged).

        With the FRONTEND_STRICT_VALIDATION setting on, invalid props throw an
        uncaught error; with it off, they are logged with console.error and the
        component renders anyway.

        Reads the errors and console messages Playwright keeps for the page (up
        to the last 200 of each).
        """
        thrown = [
            error.message
            for error in page.page_errors()
            if WEB_COMPONENT_PROPS_ERROR_PREFIX in error.message
        ]
        logged = [
            message.text
            for message in page.console_messages()
            if message.type == "error"
            and WEB_COMPONENT_PROPS_ERROR_PREFIX in message.text
        ]
        return thrown, logged

    def wait_for_web_components(self, page: Page) -> None:
        """
        Wait until the loader is done with every web component on the page.

        The loader marks each element `wc-loading` while it loads its component,
        and `wc-loaded` (or `wc-error`) once it is registered and rendered. It
        starts when the page's scripts run, so before the `load` event.
        """
        page.wait_for_load_state("load")
        expect(page.locator(".wc-loading")).to_have_count(0)

    def replace_html(self, page: Page, url: str, old: str, new: str) -> None:
        """
        Replace `old` by `new` in the HTML of `url`, before the browser parses
        it. Call it before page.goto(url).

        Use it to render what the server can't be made to render, such as
        invalid web component props as a template bug would render them. Fails
        when `old` isn't in the HTML, so a template change can't make a test
        silently test nothing. Only replaces the first occurrence.
        """

        def handle(route: Route):
            response = route.fetch()
            html = response.text()
            self.assertIn(old, html)
            route.fulfill(response=response, body=html.replace(old, new, 1))

        page.route(url, handle)

    def _record_csp_violation(self, violation: dict[str, str]) -> None:
        # the listener also runs in third party frames, which have their own policy
        if not violation["documentURI"].startswith(self.live_server_url):
            return
        if any(
            source in violation["source"]
            for source in self.ignored_csp_violation_sources
        ):
            return
        # WebKit renders form controls such as <select> with inline styles in its
        # own shadow tree, and reports those against the page's policy on the host
        # element. The page can't cause or fix those, and the element has no style
        # attribute of its own. Fixed upstream, but not yet in a Playwright release:
        # https://bugs.webkit.org/show_bug.cgi?id=327212
        # https://github.com/microsoft/playwright/issues/43416
        if (
            get_driver_name() == "webkit"
            and violation["directive"] == "style-src-attr"
            and not violation["hasStyleAttribute"]
        ):
            return
        self._csp_violations.append(violation)

    def tearDown(self):
        test_id = f"{self.__class__.__name__}.{self._testMethodName}"

        # a trace can only be merged once complete, so write those per context elsewhere
        with TemporaryDirectory() as tmp_dir:
            traces = []
            for i, (_, context) in enumerate(self._traced_contexts):
                trace = Path(tmp_dir) / f"{i}.zip"
                context.tracing.stop(path=trace)
                traces.append(trace)
            if traces:
                merge_traces(traces, Path(PLAYWRIGHT_TRACE_DIR) / f"{test_id}.zip")

        name_counts = Counter()
        for i, (name, context) in enumerate(self._traced_contexts):
            # number the contexts without a name, or with one that was used before
            number = name_counts[name] if name else i
            name_counts[name] += 1
            suffix = (f"_{name}" if name else "") + (f"_{number}" if number else "")
            video_base = os.path.join(PLAYWRIGHT_TRACE_DIR, f"{test_id}{suffix}")

            # Playwright names recorded videos with a random hash and only
            # finalizes them once the context is closed (otherwise the .webm is
            # left as a 0-byte file). Capture the handles, close the context to
            # flush the videos, then rename them to match the trace so the
            # artifacts are non-empty and identifiable.
            videos = [page.video for page in context.pages if page.video]
            context.close()
            for j, video in enumerate(videos):
                video_suffix = f"_{j}" if j > 0 else ""
                try:
                    # save_as copies (rather than moves) the recording, so delete
                    # the original random-hash file afterwards to avoid a duplicate.
                    video.save_as(f"{video_base}{video_suffix}.webm")
                    video.delete()
                except Exception:  # best-effort; never fail a test on artifacts
                    pass

        super().tearDown()

        if not self.allow_csp_violations:
            self.assertEqual(
                self._csp_violations,
                [],
                "The Content Security Policy blocked resources on the page",
            )

    @classmethod
    def live_url(cls, path="/", star=False):
        """
        prepend self.live_server_url to path
        optionally append '*' wildcard matcher (useful for page.wait_for_url() etc)
        """
        url = f"{cls.live_server_url}{path}"
        if star:
            url = f"{url}*"
        return url

    @classmethod
    def live_reverse(cls, viewname, args=None, kwargs=None, params=None, star=False):
        """
        do a reverse() url, prepend self.live_server_url
        optionally add query params to url
        optionally append '*' wildcard matcher (useful for page.wait_for_url() etc)
        """
        path = reverse(viewname, args=args, kwargs=kwargs)
        assert not (params and star), "cannot combine params and star arguments (yet)"
        url = cls.live_url(path, star=star)
        if params:
            url = furl(url).set(params).url
        return url

    @classmethod
    def get_user_bsn_login_state(cls, user: User):
        """
        login user with BSN via the digid-mock login flow and return the storage state.

        this storage state can be used to start a new context with the same cookies etc.

        to speed-up tests you can call this and save the output in setUpClass(cls).

        usage:
            user = UserFactory.create(bsn="123456782")

            user_logged_in = self.get_user_bsn_login_state(user)

            context = self.browser.new_context(storage_state=user_logged_in)
        """
        assert user.bsn, "user requires a BSN"
        assert user.pk, "user instance must be saved"

        context = cls.browser.new_context()
        page = context.new_page()

        page.goto(cls.live_reverse("digid:login"))

        # digid-mock IdP "keuze" page: pick the BSN login tile. The mock login flow
        # was reworked in django-digid-eherkenning 0.25.0 (the old "password" page
        # with username/password fields is now a single-BSN page at digid-mock:bsn).
        page.locator("#authentication_type_account_basis").click()

        page.wait_for_url(cls.live_reverse("digid-mock:bsn", star=True))

        page.locator("input[name='auth_bsn']").fill(user.bsn)
        page.get_by_role("button", name="Inloggen").click()

        page.wait_for_url(cls.live_reverse("pages-root"))

        page.close()
        login_state = context.storage_state()
        context.close()
        return login_state
