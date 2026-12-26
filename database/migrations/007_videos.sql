-- The AI reads each YouTube video once and keeps its notes. Everyone's questions use the same notes.

\getenv ai_password AI_DB_PASSWORD

create schema ai;
create role ai_service login password :'ai_password';
grant usage on schema ai to ai_service;
alter default privileges in schema ai
  grant select, insert, update, delete on tables to ai_service;

create table ai.videos (
  id         uuid primary key default gen_random_uuid(),
  youtube_id text not null unique check (youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  created_at timestamptz not null default now()
);

create table ai.video_notes (
  id         uuid primary key default gen_random_uuid(),
  video_id   uuid not null references ai.videos on delete cascade,
  at_second  int not null check (at_second >= 0),
  said       text not null,
  on_screen  text not null, -- code, formulas and tables; can be empty
  created_at timestamptz not null default now()
);

create index on ai.video_notes (video_id);

-- Shared by all users, but closed when nobody is signed in.
alter table ai.videos      enable row level security;
alter table ai.video_notes enable row level security;
create policy signed_in on ai.videos      using (signed_in_user() is not null);
create policy signed_in on ai.video_notes using (signed_in_user() is not null);
