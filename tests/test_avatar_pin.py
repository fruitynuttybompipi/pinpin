# Owner PIN guards deleting a list and clearing the board; the pixel avatar is made in settings and shows on notes.
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true;localStorage.setItem('pinpin.pets','off')")
    pg.goto(url); pg.wait_for_timeout(600)
    assert pg.locator("#avD[open]").count() == 0, "no picker on a personal board"

    # delete a list: wrong PIN keeps it, right PIN removes it
    n = pg.locator(".col").count()
    pg.locator(".col").nth(0).locator("[data-act=cmenu]").click(); pg.locator("[data-act=delcol]").click()
    assert pg.locator("#pinD[open]").count() == 1 and "DOB" in pg.locator("#pinD").inner_text(), "PIN asked, with hint"
    pg.locator("#pinin").fill("123456"); pg.locator("#pinD .btn.danger").click(); pg.wait_for_timeout(200)
    assert "Wrong PIN" in pg.locator("#pinmsg").inner_text() and pg.locator(".col").count() == n, "wrong PIN"
    pg.locator("#pinin").fill("941116"); pg.locator("#pinD .btn.danger").click(); pg.wait_for_timeout(300)
    assert pg.locator("#pinD[open]").count() == 0 and pg.locator(".col").count() == n - 1, "list deleted"

    # clear the board: PIN, then the five default lists
    pg.locator("#setbtn").click(); pg.locator("[data-act=reset]").click()
    pg.locator("#pinin").fill("941116"); pg.locator("#pinD .btn.danger").click(); pg.wait_for_timeout(300)
    assert pg.locator(".col h2").all_inner_texts() == ["Ideas", "To do", "Doing", "Review", "Done"], pg.locator(".col h2").all_inner_texts()

    # avatar from settings
    pg.locator("#setbtn").click(); pg.locator("[data-act=avedit]").click()
    assert pg.locator("#avD[open]").count() == 1
    pg.locator("#avD [data-k=g][data-v=m]").click(); pg.locator("#avD [data-k=style][data-v='1']").click()
    pg.locator("#avD [data-k=hair][data-v='4']").click(); pg.locator("#avD [data-act=avsave]").click(); pg.wait_for_timeout(300)
    assert pg.locator("#set .ava.pix").count() >= 1, "avatar in settings"
    pg.screenshot(path="shot_avatar.png")
    pg.locator("#set [data-act=close]").first.click()
    pg.wait_for_timeout(500)  # saves are batched for 250ms
    got = pg.evaluate("(JSON.parse(localStorage.getItem('pinpin.v1'))||{}).people")
    assert got and got[0]["avatar"].startswith("m."), got
    b.close()
assert not errors, errors
print("AVATAR PIN OK")
