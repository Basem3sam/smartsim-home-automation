"""
Front-end checks that need no browser.

There is no JavaScript test runner in this project, so these tests read the
files and check the promises the page makes: it is served, it only asks the
server for routes that exist, every element it looks up is in the HTML, and it
never turns server text into HTML.
"""

import re
from pathlib import Path

import pytest

from app import create_app
from core.house import build_default_house

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
STYLE_CSS = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
MAIN_JS = (ROOT / "static" / "js" / "main.js").read_text(encoding="utf-8")

REQUIRED_IDS = ["app-error", "clock", "floor-plan", "details", "console"]

# Ways to turn a string into live HTML or code.
FORBIDDEN_IN_JS = [
    "innerHTML",
    "outerHTML",
    "insertAdjacentHTML",
    "document.write",
    "eval(",
    "new Function",
]


@pytest.fixture
def client():
    return create_app().test_client()


# ---------- the files are served ----------

def test_index_is_the_smartsim_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b"<h1>SmartSim</h1>" in response.data


def test_index_links_the_stylesheet_and_the_script(client):
    html = client.get("/").get_data(as_text=True)
    assert "/static/css/style.css" in html
    assert "/static/js/main.js" in html


@pytest.mark.parametrize(
    "path, mimetypes",
    [
        ("/static/css/style.css", ("text/css",)),
        ("/static/js/main.js", ("text/javascript", "application/javascript")),
    ],
)
def test_static_files_are_served(client, path, mimetypes):
    response = client.get(path)
    assert response.status_code == 200
    assert response.mimetype in mimetypes
    assert len(response.data) > 0


# ---------- HTML and JavaScript agree ----------

@pytest.mark.parametrize("element_id", REQUIRED_IDS)
def test_index_has_the_required_element(element_id):
    assert f'id="{element_id}"' in INDEX_HTML


def test_every_element_main_js_looks_up_is_in_the_page():
    looked_up = set(re.findall(r'byId\(\s*"([^"]+)"', MAIN_JS))
    assert looked_up, "main.js should look up at least one element"
    missing = sorted(i for i in looked_up if f'id="{i}"' not in INDEX_HTML)
    assert missing == []


def test_every_api_call_in_main_js_is_a_real_route():
    calls = re.findall(r'(?:api|call)\(\s*"(GET|POST|DELETE)"\s*,\s*[`"\']([^`"\']+)', MAIN_JS)
    assert calls, "main.js should call the API"
    adapter = create_app().url_map.bind("localhost")
    for method, path in calls:
        path = re.sub(r"\$\{[^}]*\}", "1", path)  # a template slot becomes an id
        adapter.match(path, method=method)  # raises if URL or method is wrong


@pytest.mark.parametrize("device_type", sorted({
    type(device).__name__ for device in build_default_house().devices.values()
}))
def test_main_js_can_draw_every_device_type_of_the_default_house(device_type):
    assert re.search(rf"^\s*{device_type}\(device\)\s*{{", MAIN_JS, re.MULTILINE)


# ---------- safety and offline use ----------

@pytest.mark.parametrize("forbidden", FORBIDDEN_IN_JS)
def test_main_js_never_builds_html_or_code_from_strings(forbidden):
    assert forbidden not in MAIN_JS


def test_page_loads_nothing_from_other_sites():
    assert "http://" not in INDEX_HTML and "https://" not in INDEX_HTML
    assert "http://" not in STYLE_CSS and "https://" not in STYLE_CSS
    assert "@import" not in STYLE_CSS
