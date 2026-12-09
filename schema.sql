-- PINPIN team board — Supabase setup
-- Paste this whole file into Supabase > SQL Editor > New query > Run.
-- Made to sit in the same Supabase project as the content calendar: it reuses the company
-- email domain from private.app_config and copies the calendar's owner in as PINPIN owner.
-- Safe to run again after updates: it keeps your notes, lists, labels, people and leave.

create extension if not exists pgcrypto with schema extensions;
create schema if not exists private;

-- ---------- Company email domain (shared with the content calendar) ----------
create table if not exists private.app_config (
  id int primary key default 1 check (id = 1),
  email_domain text not null
);
alter table private.app_config enable row level security;
insert into private.app_config (id, email_domain) values (1, 'dcstudio.my') on conflict (id) do nothing;

-- ---------- Tables ----------
create table if not exists public.pp_members (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),
  email text not null check (position('@' in email) > 1),
  is_owner boolean not null default false,
  color text not null default '#4dabf7',
  created_at timestamptz not null default now()
);
create unique index if not exists pp_members_email_idx on public.pp_members (lower(email));
-- birthday as MM-DD (no year); the owner sets it in Settings, everyone sees it on the calendar
alter table public.pp_members add column if not exists bday text check (bday ~ '^[01][0-9]-[0-3][0-9]$');
-- pixel avatar code (avatar.js), each person sets their own through pp_set_avatar
alter table public.pp_members add column if not exists avatar text;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'pp_members_avatar_check') then
    alter table public.pp_members add constraint pp_members_avatar_check check (avatar is null or avatar ~ '^[mf](\.[0-9]{1,2}){5}$');
  end if;
end $$;

create table if not exists public.pp_lists (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),
  pos double precision not null default 0,
  is_done boolean not null default false,
  wip_limit int not null default 0 check (wip_limit >= 0),
  created_at timestamptz not null default now()
);

create table if not exists public.pp_labels (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),
  color text not null default '#adb5bd'
);
alter table public.pp_labels add column if not exists icon text not null default '' check (length(icon) <= 16);

-- brands: one per note, managed by the owner
create table if not exists public.pp_brands (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) > 0),
  color text not null default '#ced4da',
  created_at timestamptz not null default now()
);

-- pin board: useful links on the right of the board; anyone on the team adds or removes them
create table if not exists public.pp_links (
  id uuid primary key default gen_random_uuid(),
  title text not null default '' check (length(title) <= 80),
  url text not null check (url ~* '^https?://' and length(url) <= 2000),
  pos double precision not null default 0,
  created_at timestamptz not null default now()
);
alter table public.pp_links add column if not exists brand uuid references public.pp_brands (id) on delete set null;

create table if not exists public.pp_cards (
  id uuid primary key default gen_random_uuid(),
  list_id uuid not null references public.pp_lists(id) on delete cascade,
  pos double precision not null default 0,
  title text not null default '',
  descr text not null default '',
  due date,
  progress int not null default 0 check (progress between 0 and 100),
  color text not null default '#ffe066',
  labels uuid[] not null default '{}',
  people uuid[] not null default '{}',              -- person in charge; also who can see the note
  created_by uuid references public.pp_members(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  done_at timestamptz,                              -- when it reached a done list
  act text, act_by text, act_at timestamptz         -- latest activity line
);
alter table public.pp_cards add column if not exists brand uuid references public.pp_brands (id) on delete set null;
alter table public.pp_cards add column if not exists archived boolean not null default false;  -- hidden unless Filter > Archived
create index if not exists pp_cards_list_idx on public.pp_cards(list_id);
create index if not exists pp_cards_people_idx on public.pp_cards using gin(people);

create table if not exists public.pp_comments (
  id uuid primary key default gen_random_uuid(),
  card_id uuid not null references public.pp_cards(id) on delete cascade,
  author uuid references public.pp_members(id) on delete set null,
  author_name text not null default '',
  body text not null check (length(trim(body)) > 0),
  created_at timestamptz not null default now()
);
create index if not exists pp_comments_card_idx on public.pp_comments(card_id);

create table if not exists public.pp_leave (
  id uuid primary key default gen_random_uuid(),
  member uuid not null references public.pp_members(id) on delete cascade,
  type text not null check (type in ('AL','MC')),
  half text not null default '' check (half in ('','AM','PM')),
  date_from date not null,
  date_to date not null,
  reason text not null default '',
  created_by uuid references public.pp_members(id) on delete set null,
  created_at timestamptz not null default now(),
  check (date_to >= date_from),
  check (half = '' or date_to = date_from)
);

-- ---------- Who is signed in ----------
create or replace function public.pp_email() returns text
language sql stable as $$ select lower(coalesce(auth.jwt() ->> 'email', '')) $$;

-- A PINPIN member: company-domain Google account that is on the PINPIN people list.
create or replace function public.pp_me() returns uuid
language sql stable security definer set search_path = public as $$
  select m.id from public.pp_members m
  where lower(m.email) = public.pp_email()
    and split_part(public.pp_email(), '@', 2) = (select lower(email_domain) from private.app_config where id = 1);
$$;

-- members can't edit people, but anyone on the team may set their own avatar
create or replace function public.pp_set_avatar(a text) returns void
language sql volatile security definer set search_path = public as $$
  update public.pp_members set avatar = a where id = public.pp_me();
$$;

create or replace function public.pp_is_owner() returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce((select is_owner from public.pp_members where id = public.pp_me()), false);
$$;

create or replace function public.pp_whoami() returns json
language sql stable security definer set search_path = public as $$
  select json_build_object('email', public.pp_email(), 'id', public.pp_me(), 'owner', public.pp_is_owner(),
    'name', (select name from public.pp_members where id = public.pp_me()));
$$;

-- ---------- Rules the database enforces ----------
-- Notes: stamp creator, done time and the activity line.
create or replace function public.pp_card_stamp() returns trigger
language plpgsql security definer set search_path = public as $$
declare who text := coalesce((select name from public.pp_members where id = public.pp_me()), 'Someone');
        done boolean := coalesce((select is_done from public.pp_lists where id = new.list_id), false);
begin
  new.updated_at := now();
  if tg_op = 'INSERT' then
    new.created_by := public.pp_me();
    new.done_at := case when done then now() end;
    new.archived := false;
    new.act := 'added this'; new.act_by := who; new.act_at := now();
    return new;
  end if;
  new.created_by := old.created_by;
  new.done_at := case when not done then null when old.list_id = new.list_id and old.done_at is not null then old.done_at else now() end;
  if not done then new.archived := false; end if;                          -- taken out of Done: back on the board
  if new.list_id is distinct from old.list_id then
    new.act := 'moved this to ' || coalesce((select name from public.pp_lists where id = new.list_id), 'another list');
  elsif (new.title, new.descr, new.due, new.labels, new.people, new.color) is distinct from
        (old.title, old.descr, old.due, old.labels, old.people, old.color) then
    new.act := 'edited this';
  elsif new.progress is distinct from old.progress then
    new.act := 'set progress to ' || new.progress || '%';
  else
    new.act := old.act; new.act_by := old.act_by; new.act_at := old.act_at;   -- only reordered
    return new;
  end if;
  new.act_by := who; new.act_at := now();
  return new;
end $$;
drop trigger if exists pp_card_stamp on public.pp_cards;
create trigger pp_card_stamp before insert or update on public.pp_cards
  for each row execute function public.pp_card_stamp();

-- Done lists keep at most 20 notes: when a note lands there, notes done 3+ weeks ago are archived,
-- and if more than 20 are still showing, the 10 oldest are archived. Counts the whole team's notes.
create or replace function public.pp_archive_done() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if pg_trigger_depth() > 1 or not coalesce((select is_done from public.pp_lists where id = new.list_id), false) then return null; end if;
  update public.pp_cards set archived = true
    where list_id = new.list_id and not archived and done_at < now() - interval '21 days';
  if (select count(*) from public.pp_cards where list_id = new.list_id and not archived) > 20 then
    update public.pp_cards set archived = true where id in (
      select id from public.pp_cards where list_id = new.list_id and not archived order by done_at nulls first, updated_at limit 10);
  end if;
  return null;
end $$;
drop trigger if exists pp_archive_done on public.pp_cards;
create trigger pp_archive_done after insert or update of list_id on public.pp_cards
  for each row execute function public.pp_archive_done();

-- Comments: the signed-in person is always the author.
create or replace function public.pp_comment_stamp() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  new.author := public.pp_me();
  new.author_name := coalesce((select name from public.pp_members where id = new.author), 'Someone');
  new.created_at := now();
  return new;
end $$;
drop trigger if exists pp_comment_stamp on public.pp_comments;
create trigger pp_comment_stamp before insert on public.pp_comments
  for each row execute function public.pp_comment_stamp();

create or replace function public.pp_leave_stamp() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' then new.created_by := public.pp_me(); new.created_at := now();
  else new.created_by := old.created_by; new.created_at := old.created_at; end if;
  return new;
end $$;
drop trigger if exists pp_leave_stamp on public.pp_leave;
create trigger pp_leave_stamp before insert or update on public.pp_leave
  for each row execute function public.pp_leave_stamp();

-- ---------- Access ----------
-- Everyone on the team: sees all lists, labels, people and leave.
-- A note is seen only by the owner, the people tagged on it, and whoever created it.
alter table public.pp_members enable row level security;
alter table public.pp_lists enable row level security;
alter table public.pp_labels enable row level security;
alter table public.pp_brands enable row level security;
alter table public.pp_links enable row level security;
alter table public.pp_cards enable row level security;
alter table public.pp_comments enable row level security;
alter table public.pp_leave enable row level security;

do $$ declare r record; begin
  for r in select policyname, tablename from pg_policies where schemaname = 'public' and tablename like 'pp\_%' loop
    execute format('drop policy %I on public.%I', r.policyname, r.tablename);
  end loop;
end $$;

create policy "read" on public.pp_members for select to authenticated using (public.pp_me() is not null);
create policy "owner writes" on public.pp_members for all to authenticated using (public.pp_is_owner()) with check (public.pp_is_owner());

create policy "read" on public.pp_lists for select to authenticated using (public.pp_me() is not null);
create policy "owner adds" on public.pp_lists for insert to authenticated with check (public.pp_is_owner());
create policy "owner edits" on public.pp_lists for update to authenticated using (public.pp_is_owner()) with check (public.pp_is_owner());
create policy "owner deletes" on public.pp_lists for delete to authenticated using (public.pp_is_owner());

create policy "read" on public.pp_labels for select to authenticated using (public.pp_me() is not null);
create policy "add" on public.pp_labels for insert to authenticated with check (public.pp_me() is not null);
create policy "owner edits" on public.pp_labels for update to authenticated using (public.pp_is_owner()) with check (public.pp_is_owner());
create policy "owner deletes" on public.pp_labels for delete to authenticated using (public.pp_is_owner());
create policy "read" on public.pp_brands for select to authenticated using (public.pp_me() is not null);
create policy "owner adds" on public.pp_brands for insert to authenticated with check (public.pp_is_owner());
create policy "owner edits" on public.pp_brands for update to authenticated using (public.pp_is_owner()) with check (public.pp_is_owner());
create policy "owner deletes" on public.pp_brands for delete to authenticated using (public.pp_is_owner());
create policy "team" on public.pp_links for all to authenticated using (public.pp_me() is not null) with check (public.pp_me() is not null);

create policy "read" on public.pp_cards for select to authenticated
  using (public.pp_is_owner() or public.pp_me() = any(people) or (created_by is not null and created_by = public.pp_me()));
create policy "add" on public.pp_cards for insert to authenticated with check (public.pp_me() is not null);
create policy "edit" on public.pp_cards for update to authenticated
  using (public.pp_is_owner() or public.pp_me() = any(people) or (created_by is not null and created_by = public.pp_me()))
  with check (public.pp_me() is not null);
create policy "delete" on public.pp_cards for delete to authenticated
  using (public.pp_is_owner() or (created_by is not null and created_by = public.pp_me()));

-- comments follow their note (the note's own access rule applies inside exists)
create policy "read" on public.pp_comments for select to authenticated
  using (exists (select 1 from public.pp_cards c where c.id = card_id));
create policy "add" on public.pp_comments for insert to authenticated
  with check (public.pp_me() is not null and exists (select 1 from public.pp_cards c where c.id = card_id));

create policy "read" on public.pp_leave for select to authenticated using (public.pp_me() is not null);
create policy "apply" on public.pp_leave for insert to authenticated with check (public.pp_is_owner() or member = public.pp_me());
create policy "edit" on public.pp_leave for update to authenticated
  using (public.pp_is_owner() or member = public.pp_me()) with check (public.pp_is_owner() or member = public.pp_me());
create policy "delete" on public.pp_leave for delete to authenticated using (public.pp_is_owner() or member = public.pp_me());

revoke all on public.pp_brands, public.pp_links, public.pp_members, public.pp_lists, public.pp_labels, public.pp_cards, public.pp_comments, public.pp_leave from anon;
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.pp_brands, public.pp_links, public.pp_members, public.pp_lists, public.pp_labels, public.pp_cards, public.pp_comments, public.pp_leave to authenticated;
-- the daily GitHub backup (pinpin-data repo) reads every table with the Supabase secret key
grant select on public.pp_brands, public.pp_links, public.pp_members, public.pp_lists, public.pp_labels, public.pp_cards, public.pp_comments, public.pp_leave to service_role;
revoke execute on function public.pp_me(), public.pp_is_owner(), public.pp_whoami(), public.pp_set_avatar(text) from public, anon;
grant execute on function public.pp_email(), public.pp_me(), public.pp_is_owner(), public.pp_whoami(), public.pp_set_avatar(text) to authenticated;

-- ---------- Nightly backup marker ----------
-- the GitHub backup workflow (pinpin-data repo) stamps this after each run; only the owner can read it
create table if not exists public.pp_backup (
  id int primary key default 1 check (id = 1),
  at timestamptz not null,
  changed boolean not null default true
);
alter table public.pp_backup enable row level security;
drop policy if exists "owner reads" on public.pp_backup;
create policy "owner reads" on public.pp_backup for select to authenticated using (public.pp_is_owner());
revoke all on public.pp_backup from anon;
grant select on public.pp_backup to authenticated;
grant select, insert, update on public.pp_backup to service_role;

-- ---------- Live updates ----------
do $$ declare t text; begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    foreach t in array array['pp_members','pp_lists','pp_labels','pp_brands','pp_links','pp_cards','pp_comments','pp_leave'] loop
      if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = t) then
        execute format('alter publication supabase_realtime add table public.%I', t);
      end if;
    end loop;
  end if;
end $$;

-- ---------- First run ----------
-- Owner: copied from the content calendar's owner. If you don't use the calendar, add yourself instead:
--   insert into public.pp_members (name, email, is_owner) values ('Your name', 'you@dcstudio.my', true);
do $$ begin
  if to_regclass('public.team_members') is not null then
    insert into public.pp_members (name, email, is_owner)
      select name, lower(email), true from public.team_members where is_owner and email is not null
      on conflict ((lower(email))) do update set is_owner = true;
  end if;
end $$;
insert into public.pp_lists (name, pos, is_done)
  select * from (values ('Ideas', -1::double precision, false), ('To do', 0, false), ('Doing', 1, false), ('Review', 1.5, false), ('Done', 2, true)) v
  where not exists (select 1 from public.pp_lists);
insert into public.pp_brands (name, color, created_at)
  select name, color, now() + make_interval(secs => n) from (values ('DINYAN', '#ffa94d', 1), ('Musang Maju', '#69db7c', 2), ('Amway', '#74c0fc', 3), ('Gold In', '#ffd43b', 4), ('Internal', '#ced4da', 5)) v(name, color, n)
  where not exists (select 1 from public.pp_brands);
