# Done list: keeps at most 20 showing (10 oldest archived), 3-week-old done notes archived, Filter > Archived shows them.
import sys, json, time, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
now = time.time() * 1000
cards = {f"c{i}": {"id": f"c{i}", "title": f"Done {i}", "desc": "", "due": "", "progress": 100, "color": "#ffe066",
                   "labels": [], "people": [], "comments": [], "doneAt": now - (30 if i == 0 else 1) * 864e5 - i * 1000} for i in range(23)}
board = {"v": 1, "sample": False, "sound": False, "hasReview": True, "me": "p", "people": [{"id": "p", "name": "Me", "color": "#4dabf7"}], "labels": [], "leave": [],
         "cards": cards, "cols": [{"id": "todo", "name": "To do", "cards": [], "done": False, "limit": 0},
                                  {"id": "done", "name": "Done", "cards": list(cards), "done": True, "limit": 0}]}
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true;localStorage.setItem('pinpin.v1'," + json.dumps(json.dumps(board)) + ")")
    pg.goto(url); pg.wait_for_timeout(500)
    shown = pg.locator(".col").nth(1).locator(".note:not(.hide)").count()
    # 23 done: 1 is 30 days old (archived by age) -> 22 left > 20 -> 10 oldest archived -> 12 showing
    assert shown == 12, shown
    assert pg.locator(".col").nth(1).locator(".count").inner_text().startswith("12"), "count shows live notes"
    pg.locator("#fbtn").click(); pg.locator("#farch").click()
    assert pg.locator(".note:not(.hide)").count() == 11 and pg.locator(".note:not(.hide) .atag").count() == 11, "archived filter"
    assert pg.locator(".note:not(.hide)", has_text="Done 0").count() == 1, "old one archived"
    # take one out of Done: it comes back on the board
    pg.locator(".note:not(.hide)", has_text="Done 0").click(); pg.locator("#ec").select_option("todo"); pg.locator("#dlg [data-act=close]").last.click()
    pg.locator("#farch").click(); pg.wait_for_timeout(300)
    assert pg.locator(".col").nth(0).locator(".note:not(.hide)", has_text="Done 0").count() == 1, "unarchived on move"
    b.close()
assert not errors, errors
print("ARCHIVE OK")
