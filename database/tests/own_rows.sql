-- Proves that a user reaches only their own rows. Ends with a rollback, so nothing stays behind.
\set ON_ERROR_STOP on
\set asha '00000000-0000-0000-0000-00000000000a'
\set ravi '00000000-0000-0000-0000-00000000000b'

begin;

create function pg_temp.refused(command text) returns boolean language plpgsql as $$
begin
  execute command;
  return false;
exception when insufficient_privilege then return true;
end $$;

-- One plan with one lesson each. All rows of a person use that person's id, to keep this short.
create temp table people as select unnest(array[:'asha', :'ravi']::uuid[]) as id;
insert into learning.plans (id, user_id, topic, title, level, weeks, minutes_per_day, study_days, start_date, video_language)
  select id, id, 'SQL', 'SQL', 'new', 4, 25, '{1}', current_date, 'en' from people;
insert into learning.modules (id, plan_id, position, title) select id, id, 1, 'Basics' from people;
insert into learning.lessons (id, module_id, position, title, goal, minutes)
  select id, id, 1, 'Select', 'Read a table', 25 from people;
insert into learning.notes (id, lesson_id, body) select id, id, 'A note' from people;

insert into ai.videos (youtube_id, language) values ('own_rows_00', 'en');
insert into ai.lesson_videos (user_id, lesson_id, language, position, youtube_id, title)
  select id, id, 'en', 1, 'own_rows_00', 'SQL' from people;
insert into ai.video_feedback (user_id, lesson_id, youtube_id, liked, comment)
  select id, id, 'own_rows_00', true, '' from people;
insert into ai.quizzes (id, user_id, lesson_id, youtube_id) select id, id, id, 'own_rows_00' from people;
insert into ai.quiz_questions (quiz_id, position, question, choices, right_choice, why, at_second)
  select id, 1, 'Why?', '{a,b,c}', 0, 'So.', 0 from people;
insert into ai.daily_uses (user_id) select id from people;
insert into ai.questions (user_id, lesson_id, youtube_id, question, moments)
  select id, id, 'own_rows_00', 'Why?', '{}' from people;

insert into identity.users (id, email, name, password_hash) values (:'asha', 'asha@test.invalid', 'Asha', 'x');
insert into identity.sessions (user_id, token_hash, expires_at)
  values (:'asha', 'live', now() + interval '1 day'), (:'asha', 'old', now() - interval '1 day');

do $$ begin
  assert (select array_agg(token_hash) from identity.active_sessions where email = 'ASHA@test.invalid') = '{live}',
    'only a sign-in that has not expired may count';
  assert not exists (
    select from pg_class where relnamespace in ('learning'::regnamespace, 'ai'::regnamespace) and (
      relkind = 'r' and not relrowsecurity or
      relkind = 'v' and not coalesce(reloptions, '{}') @> '{security_invoker=true}')
  ), 'a table or view in learning or ai is open to every visitor';
end $$;

set local role learning_service;
do $$ begin
  assert (select count(*) from learning.plan_lessons) = 0, 'a visitor can see lessons';
  assert pg_temp.refused('select from identity.users'), 'learning_service can open the accounts';
  assert pg_temp.refused('select from ai.videos'), 'learning_service can open the videos';
end $$;

set local app.user_id = :'asha';
do $$
declare
  ravi constant text := quote_literal('00000000-0000-0000-0000-00000000000b');
  changed int;
begin
  assert (select array_agg(plan_id) from learning.plan_lessons) = array[signed_in_user()], 'Asha must see only her lesson';
  assert (select array_agg(id) from learning.notes) = array[signed_in_user()], 'Asha must see only her note';
  assert pg_temp.refused('update learning.plans set user_id = ' || ravi), 'Asha can give her plan to Ravi';
  assert pg_temp.refused('insert into learning.modules (plan_id, position, title) values (' || ravi || ', 2, ''x'')'),
    'Asha can add to the plan of Ravi';
  assert pg_temp.refused('insert into learning.notes (lesson_id, body) values (' || ravi || ', ''x'')'),
    'Asha can write in the lesson of Ravi';

  update learning.lessons set done_at = now();
  get diagnostics changed = row_count;
  assert changed = 1, 'Asha can change a lesson of Ravi';

  delete from learning.plans;
  get diagnostics changed = row_count;
  assert changed = 1, 'Asha can delete the plan of Ravi';
end $$;

reset role;
do $$ begin
  assert (select array_agg(user_id) from ai.quizzes) = '{00000000-0000-0000-0000-00000000000b}',
    'a deleted plan must take its own quizzes with it, and no others';
  assert (select array_agg(user_id) from ai.questions) = '{00000000-0000-0000-0000-00000000000b}',
    'a deleted plan must take its own questions with it, and no others';
end $$;
insert into ai.quizzes (id, user_id, lesson_id, youtube_id) values (:'asha', :'asha', :'asha', 'own_rows_00');
insert into ai.questions (user_id, lesson_id, youtube_id, question, moments)
  values (:'asha', :'asha', 'own_rows_00', 'Why?', '{}');

set local role ai_service;
do $$ begin
  assert exists (select from ai.videos where youtube_id = 'own_rows_00'), 'a signed-in user cannot use the videos';
  assert (select array_agg(user_id) from ai.lesson_videos) = array[signed_in_user()], 'Asha must see only her lesson videos';
  assert (select array_agg(user_id) from ai.video_feedback) = array[signed_in_user()], 'Asha must see only her feedback';
  assert (select array_agg(user_id) from ai.quizzes) = array[signed_in_user()], 'Asha must see only her quiz';
  assert (select array_agg(user_id) from ai.questions) = array[signed_in_user()], 'Asha must see only her questions';
  assert (select array_agg(user_id) from ai.daily_uses) = array[signed_in_user()], 'Asha must see only her AI uses';
  assert not exists (select from ai.quiz_questions), 'Asha can see the questions of Ravi';
  assert pg_temp.refused('select from learning.plans'), 'ai_service can open the plans';
  assert pg_temp.refused('select from identity.users'), 'ai_service can open the accounts';
end $$;

set local app.user_id = '';
do $$ begin
  assert not exists (select from ai.videos), 'a visitor can see videos';
  assert not exists (select from ai.lesson_videos), 'a visitor can see lesson videos';
  assert not exists (select from ai.video_feedback), 'a visitor can see feedback';
  assert not exists (select from ai.quizzes), 'a visitor can see quizzes';
  assert not exists (select from ai.questions), 'a visitor can see questions';
end $$;

rollback;
\echo All checks passed
