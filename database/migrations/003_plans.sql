-- A plan has modules, and a module has lessons.

create table learning.plans (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null default signed_in_user(), -- from identity.users
  topic           text not null check (length(topic) between 1 and 120), -- what the user typed
  title           text not null check (length(title) between 1 and 120), -- can be renamed
  level           text not null check (level in ('new', 'some', 'confident')),
  weeks           smallint not null check (weeks between 1 and 26),
  minutes_per_day smallint not null check (minutes_per_day between 10 and 180),
  study_days      smallint[] not null check (study_days <@ '{1,2,3,4,5,6,7}' and study_days <> '{}'), -- 1 is Monday
  start_date      date not null,
  status          text not null default 'building'
                  check (status in ('building', 'draft', 'active', 'finished', 'failed')),
  created_at      timestamptz not null default now()
);

create table learning.modules (
  id         uuid primary key default gen_random_uuid(),
  plan_id    uuid not null references learning.plans on delete cascade,
  position   smallint not null,
  title      text not null,
  created_at timestamptz not null default now(),
  unique (plan_id, position)
);

create table learning.lessons (
  id         uuid primary key default gen_random_uuid(),
  module_id  uuid not null references learning.modules on delete cascade,
  position   smallint not null,
  title      text not null,
  goal       text not null, -- what the user can do after it
  minutes    smallint not null check (minutes > 0),
  study_date date,          -- empty until the plan starts
  done_at    timestamptz,   -- empty until the lesson is done
  created_at timestamptz not null default now(),
  unique (module_id, position)
);

create index on learning.plans (user_id);

-- A user reaches only their own rows, even if a query forgets to ask for that.
alter table learning.plans   enable row level security;
alter table learning.modules enable row level security;
alter table learning.lessons enable row level security;

create policy own_rows on learning.plans   using (user_id = signed_in_user());
create policy own_rows on learning.modules using (plan_id in (select id from learning.plans));
create policy own_rows on learning.lessons using (module_id in (select id from learning.modules));

-- One row per lesson, with its module and plan. security_invoker keeps the rule above:
-- without it, a view shows the rows of every user.
create view learning.plan_lessons with (security_invoker = true) as
select
  p.id as plan_id,   p.title as plan_title,   p.status as plan_status,
  m.id as module_id, m.title as module_title, m.position as module_position,
  l.id as lesson_id, l.title as lesson_title, l.goal, l.minutes, l.study_date, l.done_at,
  row_number() over (partition by p.id order by m.position, l.position) as day_number
from learning.plans p
join learning.modules m on m.plan_id = p.id
join learning.lessons l on l.module_id = m.id;
