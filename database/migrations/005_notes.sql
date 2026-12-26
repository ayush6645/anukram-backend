-- What the user writes while watching a lesson.

create table learning.notes (
  id         uuid primary key default gen_random_uuid(),
  lesson_id  uuid not null references learning.lessons on delete cascade,
  at_second  int check (at_second >= 0), -- the moment in the video; empty means the whole lesson
  body       text not null check (length(body) between 1 and 5000),
  created_at timestamptz not null default now()
);

create index on learning.notes (lesson_id);

alter table learning.notes enable row level security;
create policy own_rows on learning.notes using (lesson_id in (select id from learning.lessons));
