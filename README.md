# PINPIN

A pixel-art corkboard kanban board. Tasks are sticky notes held up with pixel push pins.

- Board with lists you can drag notes between (on a phone: hold a note, then drag)
- Due dates, a calendar view, labels, people, comments and filters
- 8-bit sound effects (can be muted)
- Works on phones: one list per screen, with tabs to jump between lists

Data is saved in your browser only (localStorage). Use Settings → Copy backup to keep a copy.

## Run

Open `index.html` in a browser, or turn on GitHub Pages for this repo (Settings → Pages → Deploy from branch → `main` / root).

## Tests

```
pip install playwright && playwright install chromium
python3 tests/test_pinpin.py index.html
python3 tests/test_phone.py index.html
```
