# Copy: Done lists only notes finished in the last 5 days; leave only if it's on now or starts within 2 weeks.
import pathlib,json,time
from playwright.sync_api import sync_playwright
import sys;u=pathlib.Path(sys.argv[1]).resolve().as_uri();now=time.time()*1000;D=864e5
cards={"a":{"id":"a","title":"Finished today","desc":"","due":"","progress":100,"color":"#fff","labels":[],"people":[],"comments":[],"doneAt":now},
       "b":{"id":"b","title":"Finished 6 days ago","desc":"","due":"","progress":100,"color":"#fff","labels":[],"people":[],"comments":[],"doneAt":now-6*D}}
board={"v":1,"sample":False,"hasReview":True,"me":"p","people":[{"id":"p","name":"Me","color":"#4dabf7"}],"labels":[],"leave":[{"id":"l1","person":"p","type":"AL","half":"","from":time.strftime("%Y-%m-%d",time.localtime(now/1000+3*86400)),"to":time.strftime("%Y-%m-%d",time.localtime(now/1000+3*86400)),"reason":"","made":0,"by":"p"},{"id":"l2","person":"p","type":"AL","half":"","from":time.strftime("%Y-%m-%d",time.localtime(now/1000+20*86400)),"to":time.strftime("%Y-%m-%d",time.localtime(now/1000+21*86400)),"reason":"","made":0,"by":"p"}],"cards":cards,
       "cols":[{"id":"t","name":"To do","cards":[],"done":False,"limit":0},{"id":"d","name":"Done","cards":["a","b"],"done":True,"limit":0}]}
with sync_playwright() as p:
    b=p.chromium.launch();pg=b.new_page()
    pg.add_init_script("window.PP_LOCAL=true;localStorage.setItem('pinpin.pets','off');navigator.clipboard.writeText=t=>{window.__c=t;return Promise.resolve()};localStorage.setItem('pinpin.v1',"+json.dumps(json.dumps(board))+")")
    pg.goto(u);pg.wait_for_timeout(600);pg.locator('#cbtn').click();pg.wait_for_timeout(300);t=pg.evaluate('window.__c')
    assert "Finished today" in t and "Finished 6 days ago" not in t, t
    assert "*ON LEAVE* (1)" in t, t
    assert pg.locator(".col").nth(1).locator(".note:not(.hide)").count()==2, "9-day-old one still on the board"
    print("WEEK OK");b.close()
