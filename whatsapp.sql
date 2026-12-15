-- Telegram alerts to the owner for PINPIN and the Content Calendar (file kept as whatsapp.sql; CallMeBot's WhatsApp bot was full)
-- Both apps share one Supabase project, so this one file covers both.
-- Run AFTER schema.sql (and the calendar's schema.sql): Supabase > SQL Editor > New query > paste > Run.
-- Safe to run again: it keeps your bot token and chat id.
--
-- Make a bot: in Telegram, message @BotFather, send /newbot, copy the token. Then send your new bot any message.
-- Your chat id: open https://api.telegram.org/bot<TOKEN>/getUpdates and copy "chat":{"id": ...}.
-- Then set them ONCE in the SQL Editor (never put them in this file: the repo is public):
--   update private.notify_config set bot_token = '123456:ABC...', chat_id = '123456789' where id = 1;
-- Test:   select private.wa('PINPIN test 👋');
-- Pause:  update private.notify_config set enabled = false where id = 1;
-- Sent:   select at, msg from private.notify_log order by at desc;   (Telegram's reply: join net._http_response on id = req, last 6 hours only)
--
-- You get a message when (only for things a teammate does, not you):
--   Calendar: a post is submitted for approval
--   PINPIN:   a note is moved into Review, a comment is added, leave is applied for
-- And on weekdays at 10am (Malaysia time): who is on leave the next working day, notes due today, overdue count,
-- notes with no update for 2+ working days (Review: 3+), and posts still waiting for approval.
-- On a quiet day it says so ("Nothing special going on today").

create extension if not exists pg_net;
create extension if not exists pg_cron;
create schema if not exists private;

-- ---------- Your number and key (not exposed to the websites) ----------
create table if not exists private.notify_config (
  id int primary key default 1 check (id = 1),
  bot_token text not null default '',
  chat_id text not null default '',
  enabled boolean not null default true
);
alter table private.notify_config enable row level security;
insert into private.notify_config (id) values (1) on conflict (id) do nothing;

-- ---------- Send one Telegram message ----------
-- pg_net queues the request and sends it after the save commits, so a slow or failed send never blocks the app.
-- every queued message, kept 30 days: pg_net forgets Telegram's replies after 6 hours, this shows what was sent
create table if not exists private.notify_log (
  at timestamptz not null default now(),
  chat text not null,
  msg text not null,
  req bigint
);
alter table private.notify_log enable row level security;

create or replace function private.tg(chat text, msg text) returns void
language plpgsql security definer set search_path = public as $$
declare c private.notify_config; req bigint;
begin
  select * into c from private.notify_config where id = 1;
  if c.id is null or not c.enabled or c.bot_token = '' or coalesce(chat, '') = '' then return; end if;
  -- plain text (no parse_mode): captions with stray * or _ would make Telegram reject Markdown
  req := net.http_post('https://api.telegram.org/bot' || c.bot_token || '/sendMessage',
    jsonb_build_object('chat_id', chat, 'text', left(msg, 4000), 'link_preview_options', jsonb_build_object('is_disabled', true)));
  insert into private.notify_log (chat, msg, req) values (chat, left(msg, 4000), req);
  delete from private.notify_log where at < now() - interval '30 days';
exception when others then
  raise warning 'Telegram alert not sent: %', sqlerrm;   -- never stop the save
end $$;
revoke execute on function private.tg(text, text) from public, anon, authenticated;

-- to the owner
create or replace function private.wa(msg text) returns void
language sql security definer set search_path = public as $$
  select private.tg((select chat_id from private.notify_config where id = 1), msg);
$$;
revoke execute on function private.wa(text) from public, anon, authenticated;

-- ---------- Content Calendar: post submitted for approval ----------
create or replace function private.wa_post() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.status = 'pending' and (tg_op = 'INSERT' or old.status is distinct from 'pending') and not public.is_owner() then
    perform private.wa(format(E'📝 Post for approval\n%s · %s\n%s\nby %s\nhttps://fruitynuttybompipi.github.io/content-calendar/',
      coalesce((select name from public.brands where id = new.brand_id), 'Post'),
      to_char(new.post_date, 'Dy DD Mon'),
      left(new.caption, 120),
      coalesce((select name from public.team_members where lower(email) = public.my_email()), public.my_email())));
  end if;
  return null;
end $$;
drop trigger if exists wa_post on public.posts;
create trigger wa_post after insert or update of status on public.posts
  for each row execute function private.wa_post();

-- ---------- Content Calendar: owner approved or sent back a post -> the people it belongs to ----------
-- Unused for now: sends only to rows in public.member_telegram, which has no screen to fill it.
create or replace function private.wa_review() returns trigger
language plpgsql security definer set search_path = public as $$
declare chat text;
begin
  if public.is_owner() and to_regclass('public.member_telegram') is not null
     and (new.status = 'approved' and old.status not in ('approved', 'posted') or old.status = 'pending' and new.status = 'draft') then
    -- whoever created it and whoever it's assigned to (once each, never the owner)
    for chat in select distinct t.chat_id from public.member_telegram t
      where lower(t.email) <> public.my_email() and lower(t.email) in (lower(new.created_by),
        (select lower(email) from public.team_members where name = new.assignee))
    loop
      perform private.tg(chat, format(E'%s\n%s · %s\n%s%s\nhttps://fruitynuttybompipi.github.io/content-calendar/',
        case when new.status = 'approved' then '✅ Approved' else '↩️ Sent back' end,
        coalesce((select name from public.brands where id = new.brand_id), 'Post'),
        to_char(new.post_date, 'Dy DD Mon'),
        left(new.caption, 120),
        case when new.status = 'draft' and coalesce(new.review_note, '') <> '' then E'\nFeedback: ' || new.review_note else '' end));
    end loop;
  end if;
  return null;
end $$;
drop trigger if exists wa_review on public.posts;
create trigger wa_review after update of status on public.posts
  for each row execute function private.wa_review();

-- ---------- PINPIN: note moved into Review ----------
create or replace function private.wa_card() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (tg_op = 'INSERT' or new.list_id is distinct from old.list_id) and not public.pp_is_owner()
     and exists (select 1 from public.pp_lists where id = new.list_id and lower(trim(name)) = 'review') then
    perform private.wa(format(E'👀 Ready for review\n%s\nby %s\nhttps://fruitynuttybompipi.github.io/pinpin/',
      coalesce(nullif(new.title, ''), '(untitled)'), new.act_by));
  end if;
  return null;
end $$;
drop trigger if exists wa_card on public.pp_cards;
create trigger wa_card after insert or update of list_id on public.pp_cards
  for each row execute function private.wa_card();

-- ---------- PINPIN: new comment ----------
create or replace function private.wa_comment() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not public.pp_is_owner() then
    perform private.wa(format(E'💬 %s on "%s"\n%s',
      new.author_name, (select title from public.pp_cards where id = new.card_id), left(new.body, 300)));
  end if;
  return null;
end $$;
drop trigger if exists wa_comment on public.pp_comments;
create trigger wa_comment after insert on public.pp_comments
  for each row execute function private.wa_comment();

-- ---------- PINPIN: leave applied ----------
create or replace function private.wa_leave() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not public.pp_is_owner() then
    perform private.wa(format(E'🌴 Leave applied\n%s · %s%s\n%s%s',
      (select name from public.pp_members where id = new.member), new.type,
      case when new.half <> '' then ' (' || new.half || ')' else '' end,
      case when new.date_to = new.date_from then to_char(new.date_from, 'Dy DD Mon')
           else to_char(new.date_from, 'Dy DD Mon') || ' – ' || to_char(new.date_to, 'Dy DD Mon') end,
      case when new.reason <> '' then E'\n' || new.reason else '' end));
  end if;
  return null;
end $$;
drop trigger if exists wa_leave on public.pp_leave;
create trigger wa_leave after insert on public.pp_leave
  for each row execute function private.wa_leave();

-- ---------- Weekday morning summary ----------
-- working days (Mon-Fri) from a moment to today, Malaysia time
create or replace function private.workdays_since(t timestamptz) returns int
language sql stable as $$
  select count(*)::int from generate_series((t at time zone 'Asia/Kuala_Lumpur')::date + 1,
    (now() at time zone 'Asia/Kuala_Lumpur')::date, interval '1 day') d
  where extract(isodow from d) < 6;
$$;

create or replace function private.wa_daily() returns void
language plpgsql security definer set search_path = public as $$
declare
  today date := (now() at time zone 'Asia/Kuala_Lumpur')::date;
  -- shortcut: skips weekends only, not public holidays; add the Selangor list here if Monday-after-holiday matters
  nxt date := today + case extract(isodow from today)::int when 5 then 3 when 6 then 2 else 1 end;
  away text; due text; late int; pending int; stale text; review text;
begin
  select string_agg(format('• %s · %s%s', m.name, l.type, case when l.half <> '' then ' (' || l.half || ')' else '' end), E'\n' order by m.name)
    into away from public.pp_leave l join public.pp_members m on m.id = l.member
    where nxt between l.date_from and l.date_to;
  select string_agg('• ' || coalesce(nullif(c.title, ''), '(untitled)'), E'\n' order by c.title)
    into due from public.pp_cards c join public.pp_lists li on li.id = c.list_id
    where c.due = today and not li.is_done and not c.archived;
  select count(*) into late from public.pp_cards c join public.pp_lists li on li.id = c.list_id
    where c.due < today and not li.is_done and not c.archived;
  -- idle = working days since the last edit, move or comment (reordering doesn't count); Ideas and Done are left out
  with idle as (
    select coalesce(nullif(c.title, ''), '(untitled)') title, lower(trim(li.name)) = 'review' rev, li.name list, c.progress,
      coalesce((select string_agg(m.name, ', ' order by m.name) from public.pp_members m where m.id = any(c.people)), 'no one') who,
      private.workdays_since(greatest(coalesce(c.act_at, c.updated_at),
        coalesce((select max(k.created_at) from public.pp_comments k where k.card_id = c.id), '-infinity'))) days
    from public.pp_cards c join public.pp_lists li on li.id = c.list_id
    where not li.is_done and not c.archived and lower(trim(li.name)) <> 'ideas')
  -- e.g. "• KOLs · Christine · Doing 80% · 2d": list and progress make similar titles easy to tell apart
  select string_agg(format('• %s · %s · %s %s%% · %sd', title, who, list, progress, days), E'\n' order by days desc, title) filter (where not rev and days >= 2),
         string_agg(format('• %s · %s · %s %s%% · %sd', title, who, list, progress, days), E'\n' order by days desc, title) filter (where rev and days >= 3)
    into stale, review from idle;
  pending := case when to_regclass('public.posts') is not null
    then (select count(*) from public.posts where status = 'pending') else 0 end;
  perform private.wa(concat_ws(E'\n\n',
    '☀️ Good morning · ' || to_char(today, 'Dy DD Mon'),
    case when away is not null then '🌴 On leave ' || case when nxt = today + 1 then 'tomorrow' else to_char(nxt, 'Dy DD Mon') end || E':\n' || away end,
    case when due is not null then E'📌 Due today:\n' || due end,
    case when late > 0 then '⏰ Overdue notes: ' || late end,
    case when stale is not null then E'💤 No update for 2+ working days:\n' || stale end,
    case when review is not null then E'👀 Stuck in Review 3+ working days:\n' || review end,
    case when pending > 0 then '📝 Posts waiting for approval: ' || pending end,
    case when away is null and due is null and late = 0 and stale is null and review is null and pending = 0
      then 'Nothing special going on today 🙂' end));
end $$;
revoke execute on function private.wa_daily() from public, anon, authenticated;

-- 02:00 UTC = 10am Malaysia, Monday to Friday (re-running this file just updates the job)
select cron.schedule('whatsapp-daily', '0 2 * * 1-5', 'select private.wa_daily()');
