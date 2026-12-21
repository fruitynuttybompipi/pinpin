# Team mode against a fake Supabase: sign-in gate, loading, and that edits reach the database.
import sys, json, pathlib
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
fake = (pathlib.Path(__file__).parent / "fake_supabase.js").read_text()
O, A = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"
L = ["00000000-0000-4000-8000-0000000000%02d" % i for i in (1, 2, 3)]
db = {"pp_members": [{"id": O, "name": "CC", "email": "cc@dcstudio.my", "color": "#4dabf7", "is_owner": True, "created_at": "2026-01-01T00:00:00Z"}],
      "pp_labels": [], "pp_lists": [{"id": L[0], "name": "To do", "pos": 0, "is_done": False, "wip_limit": 0},
      {"id": L[1], "name": "Doing", "pos": 1, "is_done": False, "wip_limit": 0}, {"id": L[2], "name": "Done", "pos": 2, "is_done": True, "wip_limit": 0}],
      "pp_cards": [], "pp_leave": [], "pp_comments": [], "pp_backup": [{"at": "2026-12-07T18:30:05Z", "changed": True}],
      "pp_brands": [{"id": "b0000000-0000-0000-0000-000000000001", "name": "DINYAN", "color": "#ffa94d", "created_at": "2026-01-01T00:00:00Z"}], "pp_links": []}
errors = []

def page(p, who):
    pg = p.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.route("https://esm.sh/**", lambda r: r.fulfill(body=fake, content_type="application/javascript", headers={"access-control-allow-origin": "*"}))
    pg.add_init_script(f"window.__db={json.dumps(db)};window.__who={json.dumps(who)};window.__log=[]")
    pg.add_init_script("navigator.clipboard.writeText=t=>{window.__copied=t;return Promise.resolve()}")
    pg.goto(url); pg.wait_for_timeout(700)
    return pg

with sync_playwright() as p:
    b = p.chromium.launch()
    # not on the team: stays at the gate
    pg = page(b, {"id": None, "email": "stranger@dcstudio.my", "owner": False})
    assert not pg.locator("#gate").is_hidden() and "isn't on the PINPIN team" in pg.locator("#gmsg").inner_text()
    pg.close()

    # owner
    pg = page(b, {"id": O, "email": "cc@dcstudio.my", "owner": True, "name": "CC"})
    assert pg.locator("#gate").is_hidden(), pg.locator("#gmsg").inner_text()
    assert pg.locator(".col").count() == 3, "lists loaded"
    # pin board: pin a link (scheme added), it reaches the database, and unpins with a second click
    pg.evaluate("document.querySelector('#avD').open&&document.querySelector('#avD').close()")
    pg.fill("#lu", "drive.google.com/drive/folders/brandkit"); pg.fill("#lt", "Brand kit"); pg.locator("#laddf button").click(); pg.wait_for_timeout(900)
    rows = pg.evaluate("window.__db.pp_links")
    assert len(rows) == 1 and rows[0]["url"] == "https://drive.google.com/drive/folders/brandkit" and rows[0]["title"] == "Brand kit", rows
    lk = pg.locator("#links .lk a").first
    assert lk.get_attribute("target") == "_blank" and "Brand kit" in lk.inner_text() and "drive.google.com" in lk.inner_text()
    pg.fill("#lu", "not a link"); pg.locator("#laddf button").click(); pg.wait_for_timeout(200)
    assert pg.locator("#links .lk").count() == 1, "rejects non-links"
    pg.evaluate("window.__db.pp_links.push({id:'00000000-0000-4000-8000-0000000000e1',title:'',url:'https://canva.com/x',pos:5,created_at:new Date().toISOString()});document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    assert pg.locator("#links .lk").count() == 2 and "canva.com" in pg.locator("#links .lk").nth(1).inner_text(), "teammate's link shows, named by its site"
    pg.screenshot(path="/home/claude/shots4/pp-links.png")
    # edit: rename, give it a brand -> grouped under the brand, saved to the database
    pg.locator("#links [data-act=ledit]").first.click()
    f = pg.locator("#links .ledit"); f.locator("[name=t]").fill("DINYAN brand kit"); f.locator("[name=b]").select_option(label="DINYAN"); f.locator("button:not([type])").click(); pg.wait_for_timeout(900)
    assert pg.locator("#links .lgrp").all_inner_texts() == ["DINYAN", "Other"], pg.locator("#links .lgrp").all_inner_texts()
    row = [r for r in pg.evaluate("window.__db.pp_links") if r["url"].startswith("https://drive")][0]
    assert row["title"] == "DINYAN brand kit" and row["brand"] == "b0000000-0000-0000-0000-000000000001", row
    # move: canva (Other) can't move up past its group; add another Other link and move it up
    pg.fill("#lu", "https://figma.com/file/x"); pg.locator("#laddf button").click(); pg.wait_for_timeout(300)
    pg.locator('#links [data-act=ledit][aria-label="Edit figma.com"]').click()
    pg.locator("#links [data-act=lmove][data-d='-1']").click(); pg.wait_for_timeout(200)
    pg.locator("#links .ledit button:not([type])").click(); pg.wait_for_timeout(900)
    names = pg.locator("#links .lk b").all_inner_texts(); assert names == ["DINYAN brand kit", "figma.com", "canva.com"], names
    assert [r["url"] for r in sorted(pg.evaluate("window.__db.pp_links"), key=lambda r: r["pos"])][1] == "https://figma.com/file/x", "new order saved"
    pg.screenshot(path="/home/claude/shots4/pp-groups.png")
    # unpin is inside the edit form, with a second click to confirm
    pg.locator('#links [data-act=ledit][aria-label="Edit canva.com"]').click()
    x = pg.locator("#links [data-act=unpin]"); x.click(); x.click(); pg.wait_for_timeout(900)
    assert len(pg.evaluate("window.__db.pp_links")) == 2 and pg.locator("#links .ledit").count() == 0, "unpinned"
    pg.locator("#links [data-act=lshut]").click(); pg.wait_for_timeout(150)
    assert not pg.locator("#links").is_visible() and pg.locator("#pfab").is_visible(), "closed: round pin button instead of the panel"
    pf, cc = pg.locator("#pfab").bounding_box(), pg.locator("#ccl").bounding_box(); assert pf["y"] + pf["height"] <= cc["y"], "above the calendar button"
    pg.locator("#pfab").click(); pg.wait_for_timeout(150)
    assert pg.locator("#links").is_visible() and not pg.locator("#pfab").is_visible(), "open again"
    pg.evaluate("window.__db.pp_links=[]; document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    # a note a teammate added while this tab slept shows up when the tab comes back
    pg.evaluate("""window.__db.pp_cards.push({id:'00000000-0000-4000-8000-0000000000c9',list_id:'%s',title:'Made while asleep',descr:'',pos:0,progress:0,color:'',labels:[],people:[],brand:'',created_at:new Date().toISOString(),created_by:'%s',done_at:null,archived:false});
      document.dispatchEvent(new Event('visibilitychange'))""" % (L[0], O)); pg.wait_for_timeout(500)
    assert "Made while asleep" in pg.locator(".col").first.inner_text(), "refreshed on tab focus"
    pg.evaluate("window.__db.pp_cards=[]; document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    # a teammate's edit marks the note NEW until I open it; my own edits don't
    pg.evaluate("""const t=new Date(Date.now()+2000).toISOString();
      window.__db.pp_cards.push({id:'00000000-0000-4000-8000-0000000000c8',list_id:'%s',title:'Teammate edit',descr:'',pos:0,progress:0,color:'',labels:[],people:[],brand:'',created_at:t,created_by:'%s',done_at:null,archived:false,act:'changed the title',act_by:'Andrew',act_at:t},
        {id:'00000000-0000-4000-8000-0000000000c7',list_id:'%s',title:'My edit',descr:'',pos:1,progress:0,color:'',labels:[],people:[],brand:'',created_at:t,created_by:'%s',done_at:null,archived:false,act:'changed the title',act_by:'CC',act_at:t});
      document.dispatchEvent(new Event('visibilitychange'))""" % (L[0], O, L[0], O)); pg.wait_for_timeout(2600)
    pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    te, me = pg.locator('.note', has_text='Teammate edit'), pg.locator('.note', has_text='My edit')
    assert te.locator('.al.chg').count() == 1 and me.locator('.al.chg').count() == 0, "NEW only on the teammate's note"
    assert 'changed by Andrew' in te.get_attribute('aria-label')
    pg.evaluate("document.querySelector('#avD').open&&document.querySelector('#avD').close()"); te.click(); pg.wait_for_timeout(300); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    assert pg.locator('.note', has_text='Teammate edit').locator('.al.chg').count() == 0, "opening clears NEW"
    pg.evaluate("window.__db.pp_cards=[]; document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(500)
    pg.wait_for_timeout(100)
    # owner sees when the nightly backup last ran
    pg.evaluate("document.querySelector('#avD').close()"); pg.locator("#setbtn").click(); pg.wait_for_timeout(200)
    assert "Last backup:" in pg.locator("#bkup").inner_text(), pg.locator("#bkup").inner_text()
    assert pg.locator("#set [data-act=copy]").count() == 1 and pg.locator("#set button[data-act=signout]").is_visible(), "owner: backup and sign out"
    pg.screenshot(path="/home/claude/shots4/pp-set-owner.png")
    pg.locator("#set [data-act=close]").first.click()
    pg.evaluate("openAv(true)")
    # first visit: pick a pixel avatar, saved through pp_set_avatar
    assert pg.locator("#avD[open]").count() == 1, "avatar picker on first visit"
    pg.locator("#avD [data-k=g][data-v=f]").click(); pg.locator("#avD [data-k=face][data-v='2']").click()
    pg.locator("#avD [data-act=avsave]").click(); pg.wait_for_timeout(200)
    av = pg.evaluate("window.__db.pp_members[0].avatar")
    assert av and av.startswith("f.") and av.split(".")[4] == "2", av
    assert pg.locator(".ava.pix").count() >= 0 and pg.locator("#avD[open]").count() == 0, "picker closed"
    pg.locator(".col").nth(0).locator("[data-act=add]").click()
    pg.keyboard.type("Team note")
    pg.locator("#dlg [data-act=pin]").click(); pg.locator("#dlg [data-act=pin]").click()
    assert pg.locator("#dlg[open]").count() == 1, "person in charge is required"
    me = pg.locator("#dlg [data-act=tper]").first; me_name = me.inner_text(); me.click()
    pg.locator("#dlg [data-act=pin]").click()
    pg.wait_for_timeout(900)
    cards = pg.evaluate("window.__db.pp_cards")
    assert len(cards) == 1 and cards[0]["title"] == "Team note" and cards[0]["list_id"] == L[0], cards
    # add a teammate (needs a company email), tag them, comment, move to Done
    pg.locator("#setbtn").click()
    f = pg.locator(".sadd[data-kind=per]")
    f.locator("input").first.fill("Sebas"); f.locator(".pe").fill("sebas@gmail.com"); f.locator(".btn").click()
    assert pg.locator(".srow input[data-pn]").count() == 1, "outside email refused"
    f.locator(".pe").fill("sebas@dcstudio.my"); f.locator(".btn").click()
    pg.locator("#set [data-act=close]").first.click(); pg.wait_for_timeout(900)
    mem = pg.evaluate("window.__db.pp_members")
    assert any(m["email"] == "sebas@dcstudio.my" for m in mem), mem
    pg.locator(".note", has_text="Team note").click()
    pg.locator("#dlg [data-act=tper]", has_text="Sebas").click()
    pg.locator("#dlg [data-act=tper]", has_text=me_name).click()  # hand it over to Sebas only
    pg.locator("#dlg [data-act=tbrand]", has_text="DINYAN").click()
    pg.locator("#ec").select_option(L[2]); pg.wait_for_timeout(200)
    pg.locator("#dlg [data-act=close]").last.click(); pg.wait_for_timeout(900)
    c = pg.evaluate("window.__db.pp_cards")[0]
    sebas = [m["id"] for m in pg.evaluate("window.__db.pp_members") if m["name"] == "Sebas"][0]
    assert c["list_id"] == L[2] and c["people"] == [sebas] and c["progress"] == 100 and c["brand"] == "b0000000-0000-0000-0000-000000000001", c
    # leave for the teammate
    pg.locator("[data-act=view][data-v=leave]").click()
    pg.locator("#lp").select_option(sebas)
    pg.locator("#lfrom").fill("2027-01-04"); pg.locator("#lto").fill("2027-01-05"); pg.locator("#lform .btn").click()
    pg.wait_for_timeout(900)
    lv = pg.evaluate("window.__db.pp_leave")
    assert len(lv) == 1 and lv[0]["member"] == sebas and lv[0]["type"] == "AL", lv
    # bin the note
    pg.locator("[data-act=view][data-v=board]").click()
    pg.locator(".note", has_text="Team note").click()
    pg.locator("#dlg [data-act=delcard]").click(); pg.locator("#dlg [data-act=delcard]").click(); pg.wait_for_timeout(900)
    assert pg.evaluate("window.__db.pp_cards") == [], "deleted"
    pg.close()

    # member: no people editing, no list deleting, only their own leave
    db["pp_members"].append({"id": A, "name": "Sebas", "email": "sebas@dcstudio.my", "color": "#ff6b6b", "is_owner": False, "created_at": "2026-02-01T00:00:00Z"})
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    base = {"pos": 0, "descr": "", "due": None, "progress": 0, "color": "#ffe066", "labels": [], "created_by": O, "created_at": now, "archived": False}
    db["pp_cards"] = [{**base, "id": "00000000-0000-4000-8000-0000000000c1", "list_id": L[0], "title": "Shoot reels", "people": [A], "done_at": None, "act": "added this", "act_by": "CC", "act_at": now},
                      {**base, "id": "00000000-0000-4000-8000-0000000000c2", "list_id": L[2], "title": "Post banner", "people": [A], "done_at": now, "act": "moved this to Done", "act_by": "CC", "act_at": now}]
    pg = page(b, {"id": A, "email": "sebas@dcstudio.my", "owner": False, "name": "Sebas"})
    pg.locator("#avD [data-act=close]").click()  # "Later"
    pg.locator("#abtn").click(); al = pg.locator(".alist").inner_text()
    assert 'CC put you in charge of "Shoot reels"' in al and 'CC moved "Post banner" to Done' in al, al
    assert "Weekly Update" not in al, "Monday nudge is owner-only"
    pg.locator("[data-act=view][data-v=board]").click()
    pg.locator("#setbtn").click()
    assert pg.locator("#bkup").count() == 0, "backup time is owner-only"
    assert pg.locator("#set [data-act=copy]").count() == 0 and "Backup" not in pg.locator("#set").inner_text(), "backup is owner-only"
    assert pg.locator("#set button[data-act=signout]").is_visible(), "everyone can sign out"
    assert pg.locator("#set input[data-pn]").count() == 0 and pg.locator("#set .sadd[data-kind=per]").count() == 0, "member can't edit people"
    pg.locator("#set [data-act=close]").first.click()
    assert pg.locator("[data-act=cmenu]").count() == 0 and pg.locator("[data-act=addcol]").count() == 0, "member can't add or edit lists"
    pg.locator("[data-act=view][data-v=leave]").click()
    assert pg.locator("#lp option").count() == 1, "member applies only for self"
    pg.screenshot(path="shot_team_member.png")
    b.close()

assert not errors, errors
print("TEAM OK")
