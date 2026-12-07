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
    assert pg.locator("#jump button").count() == 5, "list switcher"
    pg.screenshot(path="m_board.png")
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
