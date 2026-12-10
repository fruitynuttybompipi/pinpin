# Alerts: due soon, overdue (every 3 days), Doing/Review idle 7+ days, someone else's leave; read state and bell count.
import sys, json, time, datetime as dt, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
now = time.time() * 1000; DAY = 864e5
iso = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
import re
HOL = set(re.findall(r"'(\d{4}-\d\d-\d\d)':", pathlib.Path(sys.argv[1]).read_text().split("const HOL=")[1].split("};")[0]))
def nextwd(n):  # first working day (not weekend, not a public holiday) at least n days ahead
    d = dt.date.today() + dt.timedelta(days=n)
    while d.weekday() > 4 or d.isoformat() in HOL: d += dt.timedelta(days=1)
    return d.isoformat()
card = lambda i, t, **o: {"id": i, "title": t, "desc": "", "due": "", "progress": 0, "color": "#ffe066", "labels": [], "people": [], "comments": [], "made": now - 20 * DAY, "upd": now, **o}
cards = {"a": card("a", "Soon note", due=iso(2), people=["p"], comments=[{"id": "m1", "by": "s", "name": "Sebas", "text": "Draft is in the folder", "at": now - 3600e3}]), "b": card("b", "Late note", due=iso(-4)),
         "c": card("c", "Idle note", upd=now - 10 * DAY), "d": card("d", "Fresh review", upd=now - 2 * DAY),
         "e": card("e", "Done late", due=iso(-9))}
board = {"v": 1, "sample": False, "sound": False, "me": "p", "labels": [],
         "people": [{"id": "p", "name": "Me", "color": "#4dabf7"}, {"id": "s", "name": "Sebas", "color": "#ff6b6b"}],
         "leave": [{"id": "L3", "person": "s", "type": "MC", "half": "", "from": nextwd(1), "to": nextwd(1), "reason": "", "made": now - 5 * DAY, "by": "s"},
                   {"id": "L1", "person": "s", "type": "AL", "half": "", "from": iso(5), "to": iso(5), "reason": "", "made": now - DAY, "by": "s"},
                   {"id": "L2", "person": "p", "type": "MC", "half": "", "from": iso(6), "to": iso(6), "reason": "", "made": now - DAY, "by": "p"}],
         "cards": cards, "cols": [{"id": "t", "name": "To do", "cards": ["a", "b"], "done": False, "limit": 1},
                                  {"id": "g", "name": "Doing", "cards": ["c"], "done": False, "limit": 0},
                                  {"id": "r", "name": "Review", "cards": ["d"], "done": False, "limit": 0},
                                  {"id": "x", "name": "Done", "cards": ["e"], "done": True, "limit": 0}]}
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true;localStorage.setItem('pinpin.v1'," + json.dumps(json.dumps(board)) + ")")
    pg.goto(url); pg.wait_for_timeout(500)
    monday = dt.date.today().weekday() == 0
    days_to_l3 = (dt.date.fromisoformat(nextwd(1)) - dt.date.today()).days
    lv_alert = 1 if days_to_l3 <= 3 else 0      # Sebas's MC: "tomorrow" or "in N days"
    expect = 6 + lv_alert + (1 if monday else 0)  # Sebas also "applied" for the MC   # 4 + comment + list over limit (+ leave soon) (+ Monday nudge)
    assert pg.locator("#ann").inner_text() == str(expect), pg.locator("#ann").inner_text()
    pg.locator("#abtn").click(); pg.wait_for_timeout(200)
    txt = pg.locator(".alist").inner_text(); print(txt)
    for want in ['"Soon note" is due in 2 days', '"Late note" is 4 days overdue', '"Idle note" in Doing has had no update for 10 days', "Sebas applied for AL", '"To do" has 2 notes, over its limit of 1'] + (["Sebas is on MC"] if lv_alert else []):
        assert want in txt, want
    assert "Fresh review" not in txt and "Done late" not in txt and "Me applied" not in txt
    pg.locator(".alit", has_text="is due in 2 days").click(); pg.wait_for_timeout(200)
    assert pg.locator("#dlg[open]").count() == 1 and pg.locator("#ann").inner_text() == str(expect - 1), "open + read"
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    assert pg.locator("#ccl").get_attribute("href") == "https://fruitynuttybompipi.github.io/content-calendar/"
    pg.locator("#abtn").click()
    pg.locator("[data-act=readall]").click()
    assert pg.locator("#ann").inner_text() == "" and pg.locator(".alit.new").count() == 0, "all read"
    assert not pg.locator("#apop").is_hidden(), "pop-out stays open after Read all"
    pg.screenshot(path="shot_alerts.png")
    pg.mouse.click(600, 600); pg.wait_for_timeout(100)
    assert pg.locator("#apop").is_hidden(), "outside click closes it"
    b.close()
assert not errors, errors
print("ALERTS OK")
