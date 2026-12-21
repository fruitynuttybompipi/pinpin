# PINPIN

A pixel-art corkboard kanban board for the DC team. Tasks are sticky notes held up with pixel push pins.

- Lists (Ideas, To do, Doing, Review, Done by default) you drag notes between (on a phone: hold a note, then drag), with due dates, labels (with an optional emoji), person in charge, progress and formatted notes (with clickable links)
- Late, due-soon (3 days) and Urgent notes get rings, badges and a little shake
- Calendar view with leave and Selangor public holidays
- On leave tab: AL / MC, half days, working-day counts, reminders the working day before
- Copy button: a ready-to-paste **DC Weekly Update** for chat (To do, Doing, Review, Done, then leave)
- Pixel avatars: everyone picks one on their first visit (body, skin, hair, hair colour, face, shirt) and can change it in Settings. They also show on the Content Calendar, which loads `avatar.js` from this site.
- Birthdays: the owner sets each person's birthday (month and day) in Settings. It shows on the calendar with a cake, the bell tells the team the day before and on the day, and the board shows a birthday banner that day.
- Brands (DINYAN, Musang Maju, Amway, Gold In, Internal by default): one per note, picked above Labels; the owner adds, renames, recolours or deletes them in Settings
- Labels are made in Settings; notes pick from them
- Deleting a list or clearing the board asks for the owner PIN (only its SHA-256 is in the code; it stops slips, not a determined person)
- Alerts (bell): leave applications and teammates on leave (3 days before, the day before, on the day), notes due within 3 days and on the day, overdue every 3 days, Doing/Review notes idle 7+ days, being put in charge, your notes moved to Done, lists over their limit, and a Monday reminder to send the DC Weekly Update
- Content Calendar button (bottom right) links to the team content calendar
- Board pets: Oreo the naughty cat and Kaya the lazy corgi wander along the bottom now and then; tap to pet them (Settings to turn off)
- Done shows the newest 15 notes: older ones, and anything done more than 2 weeks ago, are archived. See them with **Filter > Archived**. The copied weekly update lists only what was finished in the last 5 days, and leave that is on now or starts within 2 weeks. Every new note needs a person in charge.

## Team mode (Google sign-in, company accounts only)

PINPIN saves to the same Supabase project as the content calendar, in its own `pp_` tables.

**Who sees what** (enforced by the database, not just the screen):
- **Owner:** everything.
- **Team members:** only notes they created or are tagged on as person in charge. A note tagged to two or three people is shared by those people.
- **Everyone:** lists, labels, people, leave and holidays. Leave day totals: owner sees all, members see their own.
- Members can add notes, edit notes they can see, tag people, delete notes they created, and add labels.
  Only the owner manages people, edits or deletes labels, and adds, edits or deletes lists (default lists: Ideas, To do, Doing, Review, Done). A member can't take themselves off a note someone else made.

### Set up
1. **Database:** open Supabase > SQL Editor > New query, paste all of `schema.sql`, and click **Run**.
   It reads your company email domain from the calendar's settings and makes the calendar's owner the PINPIN owner.
   Safe to run again after updates.
2. **Sign-in address:** Supabase > Authentication > URL Configuration > Redirect URLs: make sure
   `https://fruitynuttybompipi.github.io/pinpin/**` is covered (add it, unless `https://fruitynuttybompipi.github.io/**` is already there).
   Google sign-in itself needs no change: it's the calendar's, and its consent screen is Internal (company accounts only).
3. **GitHub Pages:** repo Settings > Pages > Deploy from a branch > `main` / `(root)`.
4. **Team:** open the site, sign in, then Settings (⋯) > People: add each person with their company email. Only people listed can sign in.
5. **Old board (optional):** on the old single-device board, Settings > Copy backup. On the team board, Settings > paste it > **Add backup to team board**.

### Telegram alerts (owner only, optional)
`whatsapp.sql` sends the owner Telegram messages through their own bot, for PINPIN and the content calendar (same Supabase project):
a post submitted for approval, a note moved into Review, a new comment, leave applied (only when a teammate does it), plus a weekday 10am summary (also notes idle 2+ working days, Review 3+; says so on a quiet day).
(It was built for CallMeBot WhatsApp first; CallMeBot was full, so it sends to Telegram.)
1. In Telegram, message @BotFather, send `/newbot`, copy the token. Send your new bot any message.
2. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy your chat id (`"chat":{"id": ...}`).
3. Supabase > SQL Editor: paste all of `whatsapp.sql` and **Run**.
4. In the SQL Editor (not in the file: this repo is public), run
   `update private.notify_config set bot_token = '…', chat_id = '…' where id = 1;` then `select private.wa('test');`

`config.js` holds the Supabase project URL and publishable key (safe in a public site). Empty it to run the board on one device with no sign-in.

### Pin board
The right side of the board holds the team's useful links (Drive folders, brand kits, logins). Anyone on the team can pin, edit (name, link, brand), move up or down, or unpin; links open in a new tab. Once a link has a brand, links are grouped by brand (no brand: Other). Fold it with the – button (remembered per device; phones start folded). Stored in `pp_links`.

## Tests

```
pip install playwright && playwright install chromium
python3 tests/test_pinpin.py index.html    # single-device board
python3 tests/test_phone.py index.html     # phone layout
python3 tests/test_archive.py index.html   # Done auto-archive
python3 tests/test_team.py index.html      # team mode against a fake Supabase
python3 tests/test_alerts.py index.html    # Alerts tab
python3 tests/test_pets.py index.html      # board pets
```
Database rules (Postgres 16): load `tests/db/stub.sql`, then `schema.sql`, then run `tests/db/rls_test.sql` and `tests/db/arch_test.sql` with psql.
Telegram alerts: load `tests/db/stub.sql`, `tests/db/whatsapp_stub.sql`, `schema.sql`, then `whatsapp.sql` without its `create extension` lines, then run `tests/db/whatsapp_test.sql`.
