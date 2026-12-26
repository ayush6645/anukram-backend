-- A short quiz about one video of a lesson. The server keeps the right answers and counts the score.

create table ai.quizzes (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default signed_in_user(), -- from identity.users
  lesson_id  uuid not null,                          -- from learning.lessons
  youtube_id text not null check (youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  created_at timestamptz not null default now(),
  unique (user_id, lesson_id, youtube_id)
);

create table ai.quiz_questions (
  id           uuid primary key default gen_random_uuid(),
  quiz_id      uuid not null references ai.quizzes on delete cascade,
  position     smallint not null,
  question     text not null,
  choices      text[] not null check (cardinality(choices) = 3),
  right_choice smallint not null check (right_choice between 0 and 2), -- 0 is the first choice
  why          text not null,
  at_second    int not null check (at_second >= 0), -- where the video explains it
  chosen       smallint check (chosen between 0 and 2), -- empty until the user answers
  created_at   timestamptz not null default now(),
  unique (quiz_id, position)
);

alter table ai.quizzes        enable row level security;
alter table ai.quiz_questions enable row level security;
create policy own_rows on ai.quizzes        using (user_id = signed_in_user());
create policy own_rows on ai.quiz_questions using (quiz_id in (select id from ai.quizzes));

-- A deleted plan takes its quizzes with it. "security definer", because learning_service cannot open ai.
create function ai.delete_lesson_quizzes() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  delete from ai.quizzes where lesson_id = old.id;
  return null;
end $$;

create trigger delete_quizzes after delete on learning.lessons
for each row execute function ai.delete_lesson_quizzes();
