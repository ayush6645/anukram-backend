-- Like or dislike for a suggested video. Only for us: it is never shown as a YouTube like.

create table ai.video_feedback (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default signed_in_user(), -- from identity.users
  lesson_id  uuid not null,                          -- from learning.lessons
  youtube_id text not null check (youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  liked      boolean not null,                       -- false is a dislike
  comment    text not null check (length(comment) <= 1000), -- can be empty
  created_at timestamptz not null default now(),
  unique (user_id, lesson_id, youtube_id)
);

alter table ai.video_feedback enable row level security;
create policy own_rows on ai.video_feedback using (user_id = signed_in_user());
