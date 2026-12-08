\set ON_ERROR_STOP 1
\set QUIET 1
create or replace function pg_temp.as_user(e text) returns void language sql as $$ select set_config('request.jwt.claims', json_build_object('email', e)::text, false) $$;
-- seed as superuser
insert into pp_members (name, email) values ('Sebas','sebas@dcstudio.my'),('Christine','christine@dcstudio.my'),('Outsider','x@gmail.com');
create temp table ids as select (select id from pp_members where email='cc@dcstudio.my') o, (select id from pp_members where name='Sebas') a, (select id from pp_members where name='Christine') b,
  (select id from pp_lists where name='To do') todo, (select id from pp_lists where name='Doing') doing, (select id from pp_lists where name='Done') done;
grant select on ids to authenticated;
\echo owner bootstrapped from calendar:
select name, is_owner from pp_members where is_owner;

set role authenticated;
select pg_temp.as_user('cc@dcstudio.my');
insert into pp_cards (id, list_id, title, people) select '00000000-0000-0000-0000-000000000001', todo, 'card1 for Sebas', array[a] from ids;
insert into pp_cards (id, list_id, title, people) select '00000000-0000-0000-0000-000000000002', todo, 'card2 Sebas+Christine', array[a,b] from ids;
insert into pp_cards (id, list_id, title) select '00000000-0000-0000-0000-000000000003', todo, 'card3 owner only' from ids;
\echo owner sees (expect 3):
select count(*) from pp_cards;

select pg_temp.as_user('sebas@dcstudio.my');
\echo Sebas sees (expect card1, card2):
select title from pp_cards order by title;
-- Sebas adds his own untagged note through an upsert, like the app does
insert into pp_cards (id, list_id, title) select '00000000-0000-0000-0000-000000000004', todo, 'card4 by Sebas' from ids
  on conflict (id) do update set title = excluded.title;
insert into pp_cards (id, list_id, title, people) select '00000000-0000-0000-0000-000000000004', doing, 'card4 by Sebas, moved', '{}' from ids
  on conflict (id) do update set title = excluded.title, list_id = excluded.list_id;
\echo Sebas card4 after move (expect act moved this to Doing by Sebas):
select title, act, act_by, created_by = (select a from ids) as mine from pp_cards where title like 'card4%';

select pg_temp.as_user('christine@dcstudio.my');
\echo Christine sees (expect card2 only):
select title from pp_cards order by title;
\echo Christine edits card1 she cannot see (expect 0 rows):
with u as (update pp_cards set title='hacked' where id='00000000-0000-0000-0000-000000000001' returning 1) select count(*) from u;
\echo Christine deletes card2 she did not create (expect 0 rows):
with d as (delete from pp_cards where id='00000000-0000-0000-0000-000000000002' returning 1) select count(*) from d;
\echo Christine comments on card2 (ok), author forced to her:
insert into pp_comments (card_id, body, author_name) values ('00000000-0000-0000-0000-000000000002','on it','Fake Name');
select author_name, body from pp_comments;
\echo Christine comments on card1 she cannot see (expect error):
do $$ begin insert into pp_comments (card_id, body) values ('00000000-0000-0000-0000-000000000001','peek'); raise notice 'FAIL: allowed';
  exception when insufficient_privilege then raise notice 'ok: blocked'; end $$;
\echo Christine applies leave for herself (ok) and for Sebas (expect blocked):
insert into pp_leave (member, type, date_from, date_to) select b, 'AL', '2026-12-08', '2026-12-09' from ids;
do $$ begin insert into pp_leave (member, type, date_from, date_to) select a, 'MC', '2026-12-08', '2026-12-08' from ids; raise notice 'FAIL: allowed';
  exception when insufficient_privilege then raise notice 'ok: blocked'; end $$;
\echo Christine adds a label (ok), renames a label (expect 0 rows), adds a list (expect blocked), renames or deletes a list (expect 0 rows):
insert into pp_labels (id, name) values ('00000000-0000-0000-0000-0000000000aa','Brand A');
with u as (update pp_labels set name='x' returning 1) select count(*) as label_renames from u;
do $$ begin insert into pp_lists (name, pos) values ('Review', 3); raise notice 'FAIL: allowed';
  exception when insufficient_privilege then raise notice 'ok: blocked'; end $$;
with u as (update pp_lists set name='Reviewing' where name='Doing' returning 1) select count(*) as list_renames from u;
with d as (delete from pp_lists where name='Doing' returning 1) select count(*) as list_deletes from d;
\echo Christine sees the brands (expect 5), cannot add one (expect blocked):
select count(*) as brands from pp_brands;
do $$ begin insert into pp_brands (name) values ('Nope'); raise notice 'FAIL: allowed';
  exception when insufficient_privilege then raise notice 'ok: blocked'; end $$;
\echo Christine sets her own avatar (ok), then a bad code (expect blocked):
select pp_set_avatar('f.1.2.0.3.1');
select name, avatar from pp_members where avatar is not null;
do $$ begin perform pp_set_avatar('<svg>'); raise notice 'FAIL: allowed';
  exception when check_violation then raise notice 'ok: blocked'; end $$;
\echo Christine adds a person (expect blocked):
do $$ begin insert into pp_members (name, email) values ('Friend','f@dcstudio.my'); raise notice 'FAIL: allowed';
  exception when insufficient_privilege then raise notice 'ok: blocked'; end $$;

select pg_temp.as_user('sebas@dcstudio.my');
\echo Sebas sees Christine comment on card2 and her leave:
select (select count(*) from pp_comments) comments, (select count(*) from pp_leave) leave;
\echo Sebas untags himself from card1 (he did not create it):
do $$ begin update pp_cards set people='{}' where id='00000000-0000-0000-0000-000000000001'; raise notice 'ok: untag allowed';
  exception when insufficient_privilege then raise notice 'untag blocked: %', sqlerrm; end $$;
\echo Sebas now sees (expect card2, card4):
select title from pp_cards order by title;
\echo Sebas deletes his own card4 (expect 1):
with d as (delete from pp_cards where id='00000000-0000-0000-0000-000000000004' returning 1) select count(*) from d;

select pg_temp.as_user('x@gmail.com');
\echo Outsider on the list but wrong domain sees (expect 0 0 0):
select (select count(*) from pp_cards) cards, (select count(*) from pp_members) members, (select count(*) from pp_leave) leave;
select pg_temp.as_user('stranger@dcstudio.my');
\echo Company account not on the list sees (expect 0 0):
select (select count(*) from pp_cards) cards, (select count(*) from pp_lists) lists;

select pg_temp.as_user('cc@dcstudio.my');
\echo Owner moves card2 to Done (expect act + done_at set):
update pp_cards set list_id=(select done from ids) where id='00000000-0000-0000-0000-000000000002';
select act, act_by, done_at is not null as done_stamped from pp_cards where id='00000000-0000-0000-0000-000000000002';
\echo whoami for owner:
select pp_whoami();
reset role;
set role anon;
\echo anon reading notes (expect permission denied):
do $$ begin perform count(*) from pp_cards; raise notice 'FAIL: anon read';
  exception when insufficient_privilege then raise notice 'ok: anon blocked'; end $$;
