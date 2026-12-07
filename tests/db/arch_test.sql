\set ON_ERROR_STOP 1
\set QUIET 1
create or replace function pg_temp.as_user(e text) returns void language sql as $$ select set_config('request.jwt.claims', json_build_object('email', e)::text, false) $$;
set role authenticated; select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
-- 20 notes straight into Done: none archived
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n'||g from generate_series(1,20) g;
\echo after 20 in Done (expect 20 showing):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
-- one old note done 4 weeks ago, then the 21st arrives
reset role; alter table pp_cards disable trigger pp_card_stamp; update pp_cards set done_at = now() - interval '28 days' where title = 'n1'; alter table pp_cards enable trigger pp_card_stamp; set role authenticated;
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n21';
\echo after 21st (old one archived by age, then 20 left so no batch; expect 20 showing, 1 archived):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n22';
\echo after 22nd (21 showing > 20, oldest 10 archived; expect 11 showing, 11 archived):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
\echo moving an archived note back to To do un-archives it (expect f):
update pp_cards set list_id = (select id from pp_lists where name='To do') where title = 'n1';
select archived from pp_cards where title='n1';
