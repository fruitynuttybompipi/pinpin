# Members get a "please update your notes" alert from 5:30pm on the week's last working day
# (Friday, or the day before when Friday is a public holiday). The owner doesn't.
import sys, json, pathlib, datetime as dt
from playwright.sync_api import sync_playwright

url = pathlib.Path(sys.argv[1]).resolve().as_uri()
fake = (pathlib.Path(__file__).parent / "fake_supabase.js").read_text()
O, A = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"
db = {"pp_members": [{"id": O, "name": "CC", "email": "cc@dcstudio.my", "color": "#4dabf7", "is_owner": True, "created_at": "2026-01-01T00:00:00Z", "avatar": "m.0.0.0.0.0"},
                     {"id": A, "name": "Sebas", "email": "sebastian@dcstudio.my", "color": "#ff9ec7", "is_owner": False, "created_at": "2026-01-02T00:00:00Z", "avatar": "m.1.1.1.1.1"}],
      "pp_labels": [], "pp_lists": [], "pp_cards": [], "pp_leave": [], "pp_comments": [], "pp_backup": [], "pp_brands": [], "pp_links": []}
errors = []
TZ = dt.timezone(dt.timedelta(hours=8))

def bell(p, who, when):
    pg = p.new_page(timezone_id="Asia/Kuala_Lumpur")
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.clock.install(time=when)
    pg.route("https://esm.sh/**", lambda r: r.fulfill(body=fake, content_type="application/javascript", headers={"access-control-allow-origin": "*"}))
    pg.add_init_script(f"window.__db={json.dumps(db)};window.__who={json.dumps(who)};window.__log=[]")
    pg.goto(url); pg.wait_for_timeout(800)
    pg.locator("#abtn").click(); pg.wait_for_timeout(200)
    t = pg.locator("#apop").inner_text(); pg.close(); return t

member, owner = {"id": A, "email": "sebastian@dcstudio.my", "owner": False, "name": "Sebas"}, {"id": O, "email": "cc@dcstudio.my", "owner": True, "name": "CC"}
with sync_playwright() as p:
    b = p.chromium.launch()
    fri = dt.datetime(2026, 12, 18, 17, 31, tzinfo=TZ)
    assert "please update your notes" in bell(b, member, fri), "Friday 5:31pm"
    assert "please update your notes" not in bell(b, member, fri.replace(hour=17, minute=29)), "not before 5:30pm"
    assert "please update your notes" not in bell(b, owner, fri), "owner isn't nudged"
    # 25 Dec 2026 is a Friday and Christmas: Thursday 24th instead
    assert "please update your notes" in bell(b, member, dt.datetime(2026, 12, 24, 17, 45, tzinfo=TZ)), "moved to Thursday"
    assert "please update your notes" not in bell(b, member, dt.datetime(2026, 12, 17, 17, 45, tzinfo=TZ)), "a normal Thursday"
    b.close()
assert not errors, errors
print("FRIDAY OK")
