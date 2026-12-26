-- The top 3 YouTube videos of a lesson. Searched once, when the user opens the lesson.

alter table ai.videos add column language text not null; -- spoken in the video, like en or hi

create table ai.lesson_videos (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default signed_in_user(), -- from identity.users
  lesson_id  uuid not null,                          -- from learning.lessons
  position   smallint not null,                      -- 1 has the most views
  youtube_id text not null check (youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  title      text not null,
  match      smallint check (match between 0 and 100), -- % from our AI; empty until it is checked
  created_at timestamptz not null default now(),       -- YouTube allows us to keep a search for 30 days
  unique (user_id, lesson_id, position)
);

alter table ai.lesson_videos enable row level security;
create policy own_rows on ai.lesson_videos using (user_id = signed_in_user());
