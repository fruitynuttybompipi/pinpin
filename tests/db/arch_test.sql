\set ON_ERROR_STOP 1
\set QUIET 1
create or replace function pg_temp.as_user(e text) returns void language sql as $$ select set_config('request.jwt.claims', json_build_object('email', e)::text, false) $$;
set role authenticated; select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
-- 15 notes straight into Done: none archived
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n'||g from generate_series(1,15) g;
\echo after 15 in Done (expect 15 showing):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
-- one old note done 15 days ago, then the 16th arrives
reset role; alter table pp_cards disable trigger pp_card_stamp; update pp_cards set done_at = now() - interval '15 days' where title = 'n1'; alter table pp_cards enable trigger pp_card_stamp; set role authenticated;
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n16';
\echo after 16th (2-week-old one archived by age, 15 left; expect 15 showing, 1 archived):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
insert into pp_cards (list_id, title) select (select id from pp_lists where is_done), 'n17';
\echo after 17th (16 showing > 15, the oldest archived; expect 15 showing, 2 archived):
select count(*) filter (where not archived) showing, count(*) filter (where archived) archived from pp_cards;
\echo moving an archived note back to To do un-archives it (expect f):
update pp_cards set list_id = (select id from pp_lists where name='To do') where title = 'n1';
select archived from pp_cards where title='n1';
