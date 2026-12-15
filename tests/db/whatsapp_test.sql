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
\echo send log matches queue (expect t)
select (select count(*) from private.notify_log where msg not like 'hello%') = (select count(*) from net.sent where params ->> 'text' not like 'hello%');
select split_part(params ->> 'text', E'\n', 1) from net.sent order by ctid;
delete from net.sent;

set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
insert into pp_comments (card_id, body) select id, 'ok' from pp_cards;
update posts set status = 'draft'; update posts set status = 'pending';
\echo owner actions (expect 0)
reset role;
select count(*) from net.sent;

\echo owner reviews: creator and assignee get a message, each once; no ID = no message
insert into team_members (name, email) values ('Christine', 'christine@dcstudio.my');
insert into member_telegram values ('sebas@dcstudio.my', '111'), ('christine@dcstudio.my', '222'), ('cc@dcstudio.my', '999');
update posts set assignee = 'Christine';
set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
update posts set status = 'approved';
\echo (expect 111 and 222, both ✅ Approved)
reset role;
select params ->> 'chat_id', split_part(params ->> 'text', E'\n', 1) from net.sent order by 1;
delete from net.sent;
set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
update posts set caption = 'edited by owner';      -- no status change: nothing
update posts set status = 'posted';                 -- approved -> posted: nothing
update posts set status = 'pending';
update posts set status = 'draft', review_note = 'Brighter photo please';
\echo (expect 2 sent back with feedback, nothing else)
reset role;
select params ->> 'chat_id', replace(params ->> 'text', E'\n', ' | ') from net.sent order by 1;
delete from net.sent;
update posts set assignee = 'Sebas', status = 'pending';
set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
update posts set status = 'approved';
\echo creator is also the assignee (expect one message, 111)
reset role;
select params ->> 'chat_id' from net.sent;
delete from net.sent;
delete from member_telegram;
update posts set status = 'pending';
set role authenticated;
select pg_temp.as_user('cc@dcstudio.my') \g /dev/null
update posts set status = 'approved';
\echo no Telegram IDs (expect 0)
reset role;
select count(*) from net.sent;

\echo daily summary (expect Due today, Overdue, No update: Idle note, Stuck in Review: Banner, Posts waiting; no Fresh note, no Idea)
update pp_cards set due = (now() at time zone 'Asia/Kuala_Lumpur')::date where title = 'Banner';
insert into pp_cards (list_id, title, due) select id, 'Old', '2026-01-01' from pp_lists where name = 'To do';
insert into pp_cards (list_id, title) select id, 'Idle note' from pp_lists where name = 'Doing';
insert into pp_cards (list_id, title) select id, 'Fresh note' from pp_lists where name = 'Doing';
insert into pp_cards (list_id, title) select id, 'Idea' from pp_lists where name = 'Ideas';
alter table pp_cards disable trigger pp_card_stamp;
update pp_cards set act_at = now() - interval '10 days' where title in ('Idle note', 'Banner', 'Idea');
update pp_cards set people = array[(select id from pp_members where name = 'Sebas')] where title = 'Idle note';
alter table pp_cards enable trigger pp_card_stamp;
delete from pp_comments;
select private.wa_daily();
select params ->> 'text' from net.sent;
delete from net.sent;
\echo a comment counts as an update (expect no Stuck in Review section)
insert into pp_comments (card_id, body) select id, 'nudge' from pp_cards where title = 'Banner';
select private.wa_daily();
select position('Stuck in Review' in params ->> 'text') = 0 from net.sent;
delete from net.sent;
\echo quiet day (expect 1 message: Nothing special going on today)
delete from pp_cards; delete from posts; delete from pp_leave;
select private.wa_daily();
select params ->> 'text' from net.sent;
\echo workdays_since a Friday seen on Monday (expect 1)
select private.workdays_since('2026-12-04 12:00+08') - private.workdays_since('2026-12-07 12:00+08');
\echo cron job (expect whatsapp-daily 0 2 * * 1-5)
select jobname, schedule from cron.job;
