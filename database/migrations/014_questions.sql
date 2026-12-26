-- What a user asked about the videos of a lesson. The AI reads the last ones before it answers.

create table ai.questions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default signed_in_user(), -- from identity.users
  lesson_id  uuid not null,                          -- from learning.lessons
  youtube_id text not null check (youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  question   text not null,
  answer     text,           -- empty: the video does not cover it
  moments    int[] not null, -- seconds in the video
  created_at timestamptz not null default now()
);
create index on ai.questions (user_id, lesson_id, created_at);

alter table ai.questions enable row level security;
create policy own_rows on ai.questions using (user_id = signed_in_user());

-- A deleted plan takes its questions with it, like its quizzes.
create function ai.delete_lesson_questions() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  delete from ai.questions where lesson_id = old.id;
  return null;
end $$;

create trigger delete_questions after delete on learning.lessons
for each row execute function ai.delete_lesson_questions();
