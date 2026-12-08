\set ON_ERROR_STOP 1
\set QUIET 1
create or replace function pg_temp.as_user(e text) returns void language sql as $$ select set_config('request.jwt.claims', json_build_object('email', e)::text, false) $$;
insert into pp_members (name, email) values ('Sebas', 'sebas@dcstudio.my');
insert into team_members (name, email) values ('Sebas', 'sebas@dcstudio.my');
insert into brands (name) values ('DINYAN');

\echo no key yet: nothing sent (expect 0)
select private.wa('hello');
select count(*) from net.sent;
update private.notify_config set bot_token = '42:TOKEN', chat_id = '777' where id = 1;
select private.wa('hello');
\echo with token: one send to Telegram (expect 1, https://api.telegram.org/bot42:TOKEN/sendMessage, 777, hello)
select count(*), min(url), min(params ->> 'chat_id'), min(params ->> 'text') from net.sent;
delete from net.sent;

set role authenticated;
select pg_temp.as_user('sebas@dcstudio.my') \g /dev/null
insert into posts (brand_id, post_date, caption, status) select id, '2026-12-10', 'Year end sale', 'draft' from brands;
update posts set status = 'pending';
update posts set caption = 'Year end sale!';        -- still pending: no repeat
insert into pp_cards (list_id, title) select id, 'Banner' from pp_lists where name = 'To do';
update pp_cards set list_id = (select id from pp_lists where name = 'Review');
insert into pp_comments (card_id, body) select id, 'Done, please check' from pp_cards;
insert into pp_leave (member, type, date_from, date_to) select id, 'AL', '2026-12-24', '2026-12-24' from pp_members where name = 'Sebas';
\echo teammate actions (expect 4: post for approval, review, comment, leave)
reset role;
select split_part(params ->> 'text', E'\n', 1) from net.sent order by ctid;
delete from net.sent;

set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
insert into pp_comments (card_id, body) select id, 'ok' from pp_cards;
update posts set status = 'draft'; update posts set status = 'pending';
\echo owner actions (expect 0)
reset role;
select count(*) from net.sent;

\echo daily summary (expect 1 message with Due today, Overdue, Posts waiting)
update pp_cards set due = (now() at time zone 'Asia/Kuala_Lumpur')::date where title = 'Banner';
insert into pp_cards (list_id, title, due) select id, 'Old', '2026-01-01' from pp_lists where name = 'To do';
select private.wa_daily();
select params ->> 'text' from net.sent;
delete from net.sent;
\echo empty day sends nothing (expect 0)
delete from pp_cards; delete from posts;
select private.wa_daily();
select count(*) from net.sent;
\echo cron job (expect whatsapp-daily 30 0 * * 1-5)
select jobname, schedule from cron.job;
