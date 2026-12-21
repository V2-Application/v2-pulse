"""Folder links and link reports may point at a page of V2Pulse itself ("/karma-all-tasks?..."), 21-Dec-2026: the live site
and the dev server share one database, so a full address would send one of them to the other."""
import pytest
from fastapi import HTTPException

from pulse.modules import reports as rp


@pytest.mark.unit
@pytest.mark.parametrize("url", ["https://example.com/x", "http://10.0.0.1:8881/a", "/karma-all-tasks",
                                 '/karma-all-tasks?sheet=TASKS&f=%7B%2213%22%3A%5B%22AUDIT%22%5D%7D'])
def test_link_ok_accepts_web_links_and_own_pages(url):
    assert rp.link_ok(url)


@pytest.mark.unit
@pytest.mark.parametrize("url", ["", None, "//evil.example/x", "javascript:alert(1)", "karma-all-tasks", "/a b",
                                 "/\\evil.example", "ftp://x/y", "data:text/html,hi"])
def test_link_ok_refuses_other_sites_and_schemes(url):
    assert not rp.link_ok(url)


class Cur:
    def __init__(self):
        self.sql = []

    def execute(self, sql, args=None):
        self.sql.append((sql, args))

    def fetchone(self):
        return {"n": 10, "id": "new-item"}


@pytest.mark.unit
def test_folder_link_to_own_page_is_saved():
    cur = Cur()
    rp._add_item(cur, {"id": "f1"}, "link", "/karma-detailed?sheet=DETAIL", "Y/N", None)
    assert cur.sql[-1][1][5] == "/karma-detailed?sheet=DETAIL"


@pytest.mark.unit
def test_folder_link_to_other_host_without_scheme_is_refused():
    with pytest.raises(HTTPException) as e:
        rp._add_item(Cur(), {"id": "f1"}, "link", "//evil.example/x", "x", None)
    assert e.value.status_code == 422


@pytest.mark.unit
def test_link_report_to_own_page_passes_validation():
    b = rp.ReportIn(code="kx-test", name="Karma test", kind="link", url="/karma-all-issues?sheet=ISSUES")
    rp._validate_report(Cur(), b)   # no error
    with pytest.raises(HTTPException):
        rp._validate_report(Cur(), rp.ReportIn(code="kx-test", name="Karma test", kind="link", url="//evil.example"))
