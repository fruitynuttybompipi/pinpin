do $$ begin if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin; end if; end $$;
-- Stand-in for the Supabase pieces schema.sql expects (roles, auth.jwt, realtime publication, the content calendar team table).
create schema extensions;
-- minimal stand-in for the Supabase bits schema.sql relies on
create role anon nologin; create role authenticated nologin;
create schema auth;
create function auth.jwt() returns jsonb language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
grant usage on schema auth to anon, authenticated; grant execute on function auth.jwt() to anon, authenticated;
create publication supabase_realtime;
-- the content calendar's team table, with its owner
create table public.team_members (id uuid primary key default gen_random_uuid(), name text, email text, is_owner boolean default false);
insert into public.team_members (name, email, is_owner) values ('CC', 'cc@dcstudio.my', true), ('Designer', 'd@dcstudio.my', false);
