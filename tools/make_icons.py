# Builds PINPIN icons from one 16x16 pixel map (nearest-neighbour scaling keeps pixels crisp).
import sys
from PIL import Image
out = sys.argv[1]
G = ["cccccccccccccccc","cccccckkkkcccCcc","ccCccckrwrrkcccc","ccccckrrrrkccccc","ckkkkkkRRkkkkkkc",
     "ckyyyyykyyyyyykS","ckyyyyyyyyyyyykS","ckyllllllllyyykS","ckyyyyyyyyyyyykS","ckyllllllyyyyykS",
     "ckyyyyyyyyyyyykS","ckylllllllllyykS","ckyyyyyyyyyyyykS","ckkkkkkkkkkkkkkS","ccSSSSSSSSSSSSSS","cCccccccccccCccc"]
G[2] = "ccCcckrwrrkccccc"  # pin head row (5 cork, k r w r r k, 5 cork)
C = {"c":"#c98b52","C":"#a86f3f","S":"#8d5a30","k":"#1d120a","y":"#ffe066","l":"#d4a72c","r":"#ff4d4d","R":"#a82222","w":"#ffffff"}
assert len(G) == 16 and all(len(r) == 16 for r in G), [len(r) for r in G]
def grid(pad=0):
    n = 16 + 2*pad; im = Image.new("RGB", (n, n), C["c"])
    for y, row in enumerate(G):
        for x, ch in enumerate(row): im.putpixel((x+pad, y+pad), tuple(int(C[ch][i:i+2], 16) for i in (1, 3, 5)))
    return im
up = lambda im, s: im.resize((s, s), Image.NEAREST)
g = grid()
for s in (192, 512): up(g, s).save(f"{out}/icon-{s}.png")
up(grid(1), 180).save(f"{out}/apple-touch-icon.png")  # 18x18 grid x10, cork margin for iOS corner rounding
up(g, 48).save(f"{out}/favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
rects = "".join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{C[ch]}"/>' for y, r in enumerate(G) for x, ch in enumerate(r) if ch != "c")
open(f"{out}/favicon.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect width="16" height="16" fill="{C["c"]}"/>{rects}</svg>\n')
