# Smoke test for PINPIN: add a note, drag it to Done, edit it, check calendar, no JS errors.
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1700, "height": 900})  # wide enough for 5 lists beside the pin board
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.PP_LOCAL=true")  # these tests cover the single-device board
    pg.add_init_script("navigator.clipboard.writeText=t=>{window.__copied=t;return Promise.resolve()}")
    pg.goto(url)
    pg.wait_for_timeout(800)
    assert pg.locator(".col").count() == 5, "seed lists"
    assert pg.locator(".note").count() == 7, "seed notes"

    # urgency cues on the sample notes
    assert pg.locator(".note.late", has_text="photo shoot").count() == 1, "late"
    assert pg.locator(".note.urgent", has_text="photo shoot").count() == 1, "urgent label"
    assert pg.locator(".note.soon", has_text="captions").count() == 1, "due soon"

    # + Note opens a blank editor; closing it blank leaves nothing behind
    pg.locator(".col").nth(0).locator("[data-act=add]").click()
    assert pg.locator("#dlg .need").count() == 0, "no nagging before Pin"
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    assert pg.locator(".note").count() == 7, "blank note dropped"

    # add a note to Ideas through the editor
    pg.locator(".col").nth(0).locator("[data-act=add]").click()
    pg.keyboard.type("Test note")
    pg.locator("#dlg [data-act=pin]").click()          # first click lists what's missing
    assert pg.locator("#dlg[open]").count() == 1, "pin asks first"
    miss = pg.locator("#miss").inner_text()
    assert "person in charge" in miss and not any(w in miss for w in ("due date", "label", "notes")), miss
    assert pg.locator("#dlg [data-need=desc].need, #dlg [data-need=due].need, #dlg [data-need=labels].need").count() == 0, "due, labels, notes optional"
    pg.locator("#dlg [data-act=pin]").click()
    assert pg.locator("#dlg[open]").count() == 1, "no pinning without a person in charge"
    pg.locator("#dlg [data-act=tper]").first.click()
    pg.locator("#dlg [data-act=pin]").click()
    pg.wait_for_timeout(300)
    assert pg.locator(".note", has_text="Test note").count() == 1, "note added"

    # drag it to Done
    src = pg.locator(".note", has_text="Test note").bounding_box()
    dst = pg.locator(".col").nth(4).locator(".cbody").bounding_box()
    pg.mouse.move(src["x"] + 40, src["y"] + 30)
    pg.mouse.down()
    pg.mouse.move(src["x"] + 80, src["y"] + 60, steps=5)
    pg.mouse.move(dst["x"] + 60, dst["y"] + dst["height"] - 20, steps=15)
    pg.wait_for_timeout(200)
    pg.mouse.up()
    pg.wait_for_timeout(300)
    done = pg.locator(".col").nth(4)
    assert done.locator(".note", has_text="Test note").count() == 1, "dragged to Done"
    assert done.locator(".note.isdone", has_text="Test note").count() == 1, "done stamp"
    pg.screenshot(path="shot_board.png")

    # open editor, add label + comment, set due today
    pg.wait_for_timeout(900)
    pg.locator(".note", has_text="Test note").click()
    assert pg.locator("#dlg[open]").count() == 1, "editor open"
    assert pg.locator("#dlg .newlab").count() == 0, "labels are made in settings only"
    pg.locator("#dlg [data-act=settings]").click()
    pg.locator('#set .sadd[data-kind=lab] .lic').select_option("⭐")
    pg.locator('#set .sadd[data-kind=lab] input').fill("Brand A"); pg.locator('#set .sadd[data-kind=lab] button').click()
    pg.locator("#set [data-act=close]").first.click(); pg.wait_for_timeout(200)
    pg.locator("#dlg .chip", has_text="Brand A").click()
    assert pg.locator("#dlg [data-act=tbrand]").all_inner_texts() == ["DINYAN", "MUSANG MAJU", "AMWAY", "GOLD IN", "INTERNAL"], pg.locator("#dlg [data-act=tbrand]").all_inner_texts()
    pg.locator("#dlg [data-act=tbrand]", has_text="Amway").click()
    assert pg.locator("#dlg .cform").count() == 0, "no comments section"
    # notes: plain text, links open in a new tab, HTML stays text
    assert pg.locator("#dlg [data-act=mdfmt]").count() == 0, "no formatting buttons"
    pg.locator("#eds").fill("[brief](https://example.com/brief_v2)\n- [ ] Hero shot <b>x</b>")
    pg.locator("#edue").fill(__import__("datetime").date.today().isoformat())
    assert pg.locator("#prv").inner_text() == "100%", "done list sets 100%"
    pg.locator("#epr").evaluate("e=>{e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    assert pg.locator("#prv").inner_text() == "35%", "progress slider"
    pg.screenshot(path="shot_editor.png")
    pg.locator("#dlg [data-act=close]").last.click()
    pg.wait_for_timeout(300)
    pg.locator(".note", has_text="Test note").click()
    md = pg.locator("#dlg .md")
    assert md.locator("a[href='https://example.com/brief_v2'][target=_blank]", has_text="brief").count() == 1 and "- [ ] Hero shot &lt;b&gt;x" in md.inner_html(), md.inner_html()
    pg.locator("#dlg [data-act=close]").last.click()
    n = pg.locator(".note", has_text="Test note")
    pg.wait_for_timeout(300)
    assert n.locator(".lab.brand").inner_text().upper() == "AMWAY", "brand on the note"
    assert "⭐ Brand A" in n.locator(".meta").inner_text(), n.locator(".meta").inner_text()
    pg.wait_for_timeout(300)  # dialog close event re-renders async
    assert n.locator(".lab", has_text="Brand A").count() == 1, "label shown"
    assert n.locator(".due").count() == 1, "due shown"
    assert "35%" in n.locator(".progrow").inner_text(), "progress on card"

    # copy update as a message
    pg.locator("#cbtn").click(); pg.wait_for_timeout(200)
    txt = pg.evaluate("window.__copied")
    nob, done = txt.split("*NO BRAND*")[1].split("*DONE*")[0], txt.split("✅ *DONE*")[1]
    assert "*AMWAY*" not in txt and "_Done_" not in txt, "finished work is not under its brand"
    assert "Test note" in done and "Amway · 35% · PIC: Me" in done, txt
    assert "*DINYAN*" not in txt and "Ideas" not in txt and "▓" not in txt, "empty brands and Ideas left out"
    assert "Brand A" not in txt and "Social" not in txt, "no labels in the message"
    assert nob.index("_To do_") < nob.index("_Doing_"), "lists in stage order inside a brand"
    print(txt)

    # filter by the new label
    pg.locator("#fbtn").click()
    pg.locator("#fl .chip", has_text="Brand A").click()
    assert pg.locator(".note:not(.hide)").count() == 1, "filter"
    pg.locator("[data-act=clearf]").click()
    pg.locator("#fb .chip", has_text="Amway").click()
    assert pg.locator(".note:not(.hide)").count() == 1 and pg.locator(".note:not(.hide)", has_text="Test note").count() == 1, "brand filter"
    pg.locator("[data-act=clearf]").click()

    # persistence across reload
    pg.wait_for_timeout(400)
    pg.reload()
    pg.wait_for_timeout(600)
    assert pg.locator(".note", has_text="Test note").count() == 1, "saved"

    # on leave: apply for the next working day + 2 days, reminder shows, update lists it
    import datetime as dt
    d = dt.date.today() + dt.timedelta(days=1)
    while d.weekday() > 4: d += dt.timedelta(days=1)
    pg.locator("[data-act=view][data-v=leave]").click()
    pg.locator("[data-act=ltype][data-t=MC]").click()
    while True:  # first working day ahead that isn't a public holiday
        pg.locator("#lfrom").fill(d.isoformat()); pg.locator("#lto").fill(d.isoformat())
        if "public holiday" not in pg.locator("#ldays").inner_text(): break
        d += dt.timedelta(days=1)
        while d.weekday() > 4: d += dt.timedelta(days=1)
    pg.locator("#lto").fill((d + dt.timedelta(days=2)).isoformat())
    assert "working day" in pg.locator("#ldays").inner_text(), pg.locator("#ldays").inner_text()
    pg.locator("#lform .btn").click(); pg.wait_for_timeout(200)
    assert pg.locator(".lv").count() == 1, "leave listed"
    assert not pg.locator("#remind").is_hidden() and "MC" in pg.locator("#remind").inner_text(), "reminder"
    pg.locator("#remind [data-act=rmx]").click()
    assert pg.locator("#remind").is_hidden(), "reminder closes"
    assert pg.locator(".tot td", has_text="Me").count() == 1, "totals"
    # half day on the same date counts 0.5
    pg.locator("[data-act=lhalf][data-h=PM]").click()
    pg.locator("#lfrom").fill(d.isoformat())
    assert "0.5 working day" in pg.locator("#ldays").inner_text(), pg.locator("#ldays").inner_text()
    pg.locator("#lform .btn").click(); pg.wait_for_timeout(200)
    assert pg.locator(".lv", has_text="PM half day").count() == 1, "half day listed"
    pg.screenshot(path="shot_leave.png")
    pg.locator("[role=radio]", has_text="AL").first.click(); pg.wait_for_timeout(100)
    assert pg.locator("#lr").count() == 0, "no reason asked for annual leave"
    pg.locator("[role=radio]", has_text="MC").first.click(); pg.wait_for_timeout(100)
    assert pg.locator("#lr").count() == 1, "reason still optional for MC"
    pg.locator("#cbtn").click(); pg.wait_for_timeout(200)
    txt = pg.evaluate("window.__copied")
    assert "*ON LEAVE* (2)" in txt and "Me · MC" in txt and "(0.5 day)" in txt, txt
    print(txt.split("*ON LEAVE*")[1])

    # calendar
    pg.locator("[data-act=view][data-v=cal]").click()
    assert pg.locator(".grid .mini", has_text="Test note").count() == 1, "calendar shows dated note"
    pg.screenshot(path="shot_cal.png")
    assert pg.locator(".grid .lvm").count() >= 2, "leave on calendar"  # fewer when the range hits a weekend or holiday
    for _ in range(24):   # walk to Dec 2027 to check holidays show
        if "December 2027" in pg.locator(".calhead h2").inner_text(): break
        pg.locator("[data-act=mon][data-d='1']").click()
    if "December 2027" in pg.locator(".calhead h2").inner_text():
        assert pg.locator(".day.hol .hn", has_text="Christmas").count() == 1, "holiday shown"


    # phone width
    pg.set_viewport_size({"width": 390, "height": 800})
    pg.locator("[data-act=view][data-v=board]").click()
    pg.wait_for_timeout(300)
    pg.screenshot(path="shot_phone.png")
    b.close()

assert not errors, errors
print("ALL OK")
