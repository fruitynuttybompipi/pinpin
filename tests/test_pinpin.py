# Smoke test for PINPIN: add a note, drag it to Done, edit it, check calendar, no JS errors.
import sys, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 900})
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
    assert "due date" in pg.locator("#miss").inner_text() and "notes" not in pg.locator("#miss").inner_text().lower(), "missing message"
    assert pg.locator("#dlg [data-need=desc].need").count() == 0, "notes optional"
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
    # notes: toolbar makes a checklist, bold and a link; shown formatted, boxes tick in place
    pg.locator("#eds").fill("Shot list")
    pg.locator("#eds").evaluate("e=>e.setSelectionRange(e.value.length,e.value.length)")
    pg.locator("#eds").press("Enter"); pg.locator("#eds").type("Hero shot")
    pg.locator("#dlg [data-act=mdfmt][data-k=ck]").click()
    pg.locator("#eds").press("End"); pg.locator("#eds").press("Enter"); pg.locator("#eds").type("- [ ] Flat lay")
    pg.locator("#eds").press("Enter"); pg.locator("#eds").type("big ")
    pg.locator("#dlg [data-act=mdfmt][data-k=b]").click()
    pg.locator("#eds").press("End"); pg.locator("#eds").type(" see https://example.com/brief_v2 <b>x</b>")
    assert pg.locator("#eds").input_value() == "Shot list\n- [ ] Hero shot\n- [ ] Flat lay\nbig **bold** see https://example.com/brief_v2 <b>x</b>", pg.locator("#eds").input_value()
    pg.locator("#edue").fill(__import__("datetime").date.today().isoformat())
    assert pg.locator("#prv").inner_text() == "100%", "done list sets 100%"
    pg.locator("#epr").evaluate("e=>{e.value=35;e.dispatchEvent(new Event('input',{bubbles:true}))}")
    assert pg.locator("#prv").inner_text() == "35%", "progress slider"
    pg.screenshot(path="shot_editor.png")
    pg.locator("#dlg [data-act=close]").last.click()
    pg.wait_for_timeout(300)
    pg.locator(".note", has_text="Test note").click()
    md = pg.locator("#dlg .md")
    assert md.locator("input[type=checkbox]").count() == 2 and md.locator("b", has_text="bold").count() == 1, md.inner_html()
    assert md.locator("a[href='https://example.com/brief_v2'][target=_blank]").count() == 1 and "&lt;b&gt;x" in md.inner_html(), md.inner_html()
    md.locator("input[type=checkbox]").first.check(); pg.wait_for_timeout(100)
    pg.wait_for_timeout(400)
    assert any("- [x] Hero shot" in c["desc"] for c in pg.evaluate("Object.values(JSON.parse(localStorage.getItem('pinpin.v1')).cards)")), "tick saved"
    pg.locator("#dlg [data-act=close]").last.click()
    n = pg.locator(".note", has_text="Test note")
    pg.wait_for_timeout(300)
    assert n.locator(".lab.brand").inner_text().upper() == "AMWAY", "brand on the note"
    assert "1/2" in n.locator(".meta").inner_text() and "⭐ Brand A" in n.locator(".meta").inner_text(), n.locator(".meta").inner_text()
    pg.wait_for_timeout(300)  # dialog close event re-renders async
    assert n.locator(".lab", has_text="Brand A").count() == 1, "label shown"
    assert n.locator(".due").count() == 1, "due shown"
    assert "35%" in n.locator(".progrow").inner_text(), "progress on card"

    # copy update as a message
    pg.locator("#cbtn").click(); pg.wait_for_timeout(200)
    txt = pg.evaluate("window.__copied")
    assert "*DONE*" in txt and "PIC: Me" in txt and "35%" in txt and "Test note" in txt, txt
    assert "*IDEAS*" not in txt and "▓" not in txt, txt
    assert txt.index("*TO DO*") < txt.index("*DOING*") < txt.index("*REVIEW* (0)") < txt.index("*DONE*"), "stages in order, empty Review listed"
    print(txt)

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

    # on leave: apply for the next working day + 2 days, reminder shows, update lists it
    import datetime as dt
    d = dt.date.today() + dt.timedelta(days=1)
    while d.weekday() > 4: d += dt.timedelta(days=1)
    pg.locator("[data-act=view][data-v=leave]").click()
    pg.locator("[data-act=ltype][data-t=MC]").click()
    pg.locator("#lfrom").fill(d.isoformat())
    pg.locator("#lto").fill((d + dt.timedelta(days=2)).isoformat())
    assert "working day" in pg.locator("#ldays").inner_text(), pg.locator("#ldays").inner_text()
    pg.locator("#lform .btn").click(); pg.wait_for_timeout(200)
    assert pg.locator(".lv").count() == 1, "leave listed"
    assert not pg.locator("#remind").is_hidden() and "MC" in pg.locator("#remind").inner_text(), "reminder"
    assert pg.locator(".tot td", has_text="Me").count() == 1, "totals"
    # half day on the same date counts 0.5
    pg.locator("[data-act=lhalf][data-h=PM]").click()
    pg.locator("#lfrom").fill(d.isoformat())
    assert "0.5 working day" in pg.locator("#ldays").inner_text(), pg.locator("#ldays").inner_text()
    pg.locator("#lform .btn").click(); pg.wait_for_timeout(200)
    assert pg.locator(".lv", has_text="PM half day").count() == 1, "half day listed"
    pg.screenshot(path="shot_leave.png")
    pg.locator("#cbtn").click(); pg.wait_for_timeout(200)
    txt = pg.evaluate("window.__copied")
    assert "*ON LEAVE* (2)" in txt and "Me · MC" in txt and "(0.5 day)" in txt, txt
    print(txt.split("*ON LEAVE*")[1])

    # calendar
    pg.locator("[data-act=view][data-v=cal]").click()
    assert pg.locator(".grid .mini", has_text="Test note").count() == 1, "calendar shows dated note"
    pg.screenshot(path="shot_cal.png")
    assert pg.locator(".grid .lvm").count() >= 3, "leave on calendar"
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
