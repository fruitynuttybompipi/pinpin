-- Extra stand-ins for whatsapp.sql: pg_net records requests instead of sending, pg_cron records the job,
-- and a minimal content calendar (posts, brands, my_email, is_owner) matching its schema.sql.
create schema net;
create table net.sent (url text, params jsonb);
create function net.http_post(url text, body jsonb default '{}') returns bigint language sql as $$ insert into net.sent values (url, body); select 1::bigint $$;
create schema cron;
create table cron.job (jobname text primary key, schedule text, command text);
create function cron.schedule(n text, s text, c text) returns bigint language sql as $$
  insert into cron.job values (n, s, c) on conflict (jobname) do update set schedule = excluded.schedule, command = excluded.command; select 1::bigint $$;

create table public.brands (id uuid primary key default gen_random_uuid(), name text not null);
create table public.posts (id uuid primary key default gen_random_uuid(), brand_id uuid references public.brands(id),
  post_date date not null, caption text not null, status text not null default 'draft',
  assignee text, created_by text default lower(coalesce(auth.jwt() ->> 'email', '')), review_note text);
create table public.member_telegram (email text primary key, chat_id text not null);
create function public.my_email() returns text language sql stable as $$ select lower(coalesce(auth.jwt() ->> 'email', '')) $$;
create function public.is_owner() returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.team_members where lower(email) = public.my_email() and is_owner) $$;
grant select, insert, update on public.posts, public.brands to authenticated;
grant execute on function public.my_email(), public.is_owner() to authenticated;
