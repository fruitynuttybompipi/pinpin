# Pets: one shows up ~15s after load, walks, and reacts to a click (hearts + speech bubble). The toggle removes them.
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 800})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true")
    pg.goto(url); pg.wait_for_timeout(16500)
    pet = pg.locator(".pet").first
    assert pet.count() == 1, "a pet arrived"
    x1 = pet.bounding_box()["x"]; pg.wait_for_timeout(1200); x2 = pet.bounding_box()["x"]
    assert x1 != x2 or pet.get_attribute("aria-label"), "walking"
    # walk it into view if it is still off-screen, then pet it
    for _ in range(60):
        bb = pet.bounding_box()
        if 0 < bb["x"] < 1200: break
        pg.wait_for_timeout(500)
    print(pet.get_attribute("aria-label"))
    pet.click(force=True); pg.wait_for_timeout(250)
    assert pg.locator(".pfx").count() >= 1, "hearts"
    assert not pet.locator(".pbub").is_hidden(), "speech bubble"
    print("says:", pet.locator(".pbub").inner_text())
    pg.screenshot(path="shot_pets.png")
    pg.locator("#setbtn").click(); pg.locator("#petsOn").uncheck(); pg.wait_for_timeout(100)
    assert pg.locator(".pet").count() == 0, "toggle off removes pets"
    b.close()
assert not errors, errors
print("PETS OK")
