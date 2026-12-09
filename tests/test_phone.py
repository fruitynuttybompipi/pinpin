# Phone layout check for PINPIN (iPhone-sized viewport, touch on).
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    try:
        b = p.webkit.launch(); engine = "webkit"
    except Exception:
        b = p.chromium.launch(); engine = "chromium"
    ctx = b.new_context(**p.devices["iPhone 13"]) if engine == "webkit" else b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true")  # these tests cover the single-device board
    pg.goto(url); pg.wait_for_timeout(700)
    assert pg.evaluate("document.documentElement.scrollWidth") <= 390, "page wider than phone"
    assert pg.locator("#jump button").count() == 6, "list switcher"
    pg.screenshot(path="m_board.png")
    # pin board: closed by default (even if opened last time), a round pin button above the calendar one opens it
    assert not pg.locator("#links").is_visible() and pg.locator("#pfab").is_visible(), "pin board starts closed"
    pf, cc = pg.locator("#pfab").bounding_box(), pg.locator("#ccl").bounding_box()
    assert pf["y"] + pf["height"] <= cc["y"] and abs(pf["x"] - cc["x"]) < 2, "pin button sits above the calendar button"
    pg.locator("#pfab").click(); pg.wait_for_timeout(200)
    assert pg.locator("#links").is_visible() and pg.locator("#pfab").get_attribute("aria-expanded") == "true"
    pg.fill("#lu", "canva.com/brand"); pg.locator("#laddf button").click(); pg.wait_for_timeout(200)
    assert pg.locator("#links .lk").count() == 1
    pg.screenshot(path="/home/claude/shots4/m-pin-open.png")
    pg.locator("#links [data-act=lshut]").click(); pg.wait_for_timeout(200)
    assert not pg.locator("#links").is_visible(), "closes again"
    pg.evaluate("localStorage.setItem('pinpin.linksShut','0')"); pg.reload(); pg.wait_for_timeout(700)
    assert not pg.locator("#links").is_visible(), "still starts closed on a phone"
    pg.screenshot(path="/home/claude/shots4/m-pin-closed.png")
    pg.locator("#jump button", has_text="Doing").click(); pg.wait_for_timeout(900)
    assert "on" in pg.locator("#jump button", has_text="Doing").get_attribute("class"), "switcher follows scroll"
    pg.screenshot(path="m_doing.png")
    pg.locator("#board .note").first.click(); pg.wait_for_timeout(300)
    pg.screenshot(path="m_editor.png")
    pg.locator("#dlg .x").click()
    pg.locator("[data-act=view][data-v=cal]").click(); pg.wait_for_timeout(300)
    assert pg.locator(".agenda .mini").count() >= 3, "agenda"
    pg.screenshot(path="m_cal.png", full_page=True)
    print(engine)
    b.close()
assert not errors, errors
print("PHONE OK")
