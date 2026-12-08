# Birthdays: set in Settings, shown on the calendar, a banner and alerts on the day, a heads-up the day before.
import sys, pathlib, datetime
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
today, tmr = datetime.date.today(), datetime.date.today() + datetime.timedelta(days=1)
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true;localStorage.setItem('pinpin.pets','off')")
    pg.goto(url); pg.wait_for_timeout(600)
    pg.locator("#setbtn").click()
    pg.locator('#set .sadd[data-kind=per] input').first.fill("Vane"); pg.locator('#set .sadd[data-kind=per] button').click()
    rows = pg.locator("#set .bdp")
    assert rows.count() >= 2, "a birthday picker per person"
    # me today, the next person tomorrow
    rows.nth(0).locator("[data-bm]").select_option(f"{today.month:02d}"); rows.nth(0).locator("[data-bd]").select_option(str(today.day))
    rows.nth(1).locator("[data-bm]").select_option(f"{tmr.month:02d}"); rows.nth(1).locator("[data-bd]").select_option(str(tmr.day))
    pg.locator("#set [data-act=close]").first.click(); pg.wait_for_timeout(300)
    assert "Happy birthday" in pg.locator("#bdban").inner_text(), pg.locator("#bdban").inner_text()
    pg.locator("#abtn").click(); pg.wait_for_timeout(200)
    txt = pg.locator("#apop").inner_text()
    assert "Happy birthday" in txt and "birthday is tomorrow" in txt, txt
    pg.locator("#abtn").click()
    pg.locator("[data-act=view][data-v=cal]").click(); pg.wait_for_timeout(300)
    assert pg.locator(".day.tod .bd").count() == 1, "cake on today in the calendar"
    pg.wait_for_timeout(400)
    ppl = pg.evaluate("JSON.parse(localStorage.getItem('pinpin.v1')).people")
    assert ppl[0]["bday"] == f"{today.month:02d}-{today.day:02d}", ppl
    b.close()
assert not errors, errors
print("BDAY OK")
