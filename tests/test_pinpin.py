# Smoke test for PINPIN: add a note, drag it to Done, edit it, check calendar, no JS errors.
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(url)
    pg.wait_for_timeout(800)
    assert pg.locator(".col").count() == 4, "seed lists"
    assert pg.locator(".note").count() == 7, "seed notes"

    # add a note to Ideas
    pg.locator(".col").nth(0).locator("[data-act=add]").click()
    pg.keyboard.type("Test note")
    pg.keyboard.press("Enter")
    assert pg.locator(".note", has_text="Test note").count() == 1, "note added"
    pg.keyboard.press("Escape")

    # drag it to Done
    src = pg.locator(".note", has_text="Test note").bounding_box()
    dst = pg.locator(".col").nth(3).locator(".cbody").bounding_box()
    pg.mouse.move(src["x"] + 40, src["y"] + 30)
    pg.mouse.down()
    pg.mouse.move(src["x"] + 80, src["y"] + 60, steps=5)
    pg.mouse.move(dst["x"] + 60, dst["y"] + dst["height"] - 20, steps=15)
    pg.wait_for_timeout(200)
    pg.mouse.up()
    pg.wait_for_timeout(300)
    done = pg.locator(".col").nth(3)
    assert done.locator(".note", has_text="Test note").count() == 1, "dragged to Done"
    assert done.locator(".note.isdone", has_text="Test note").count() == 1, "done stamp"
    pg.screenshot(path="shot_board.png")

    # open editor, add label + comment, set due today
    pg.wait_for_timeout(900)
    pg.locator(".note", has_text="Test note").click()
    assert pg.locator("#dlg[open]").count() == 1, "editor open"
    pg.locator("#dlg .newlab").fill("Brand A")
    pg.locator("#dlg .newlab").press("Enter")
    pg.locator("#dlg .cform input").fill("Looks good")
    pg.locator("#dlg .cform input").press("Enter")
    pg.locator("#edue").fill(__import__("datetime").date.today().isoformat())
    pg.screenshot(path="shot_editor.png")
    pg.locator("#dlg [data-act=close]").last.click()
    n = pg.locator(".note", has_text="Test note")
    pg.wait_for_timeout(300)  # dialog close event re-renders async
    assert n.locator(".lab", has_text="Brand A").count() == 1, "label shown"
    assert n.locator(".due").count() == 1, "due shown"

    # filter by the new label
    pg.locator("#fbtn").click()
    pg.locator("#fl .chip", has_text="Brand A").click()
    assert pg.locator(".note:not(.hide)").count() == 1, "filter"
    pg.locator("[data-act=clearf]").click()

    # persistence across reload
    pg.wait_for_timeout(400)
    pg.reload()
    pg.wait_for_timeout(600)
    assert pg.locator(".note", has_text="Test note").count() == 1, "saved"

    # calendar
    pg.locator("[data-act=view][data-v=cal]").click()
    assert pg.locator(".grid .mini", has_text="Test note").count() == 1, "calendar shows dated note"
    pg.screenshot(path="shot_cal.png")

    # phone width
    pg.set_viewport_size({"width": 390, "height": 800})
    pg.locator("[data-act=view][data-v=board]").click()
    pg.wait_for_timeout(300)
    pg.screenshot(path="shot_phone.png")
    b.close()

assert not errors, errors
print("ALL OK")
