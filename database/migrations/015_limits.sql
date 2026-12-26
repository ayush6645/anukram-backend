-- Two limits: how often a user may use the AI on one day, and how often one visitor may try to sign in or sign up.

create table ai.daily_uses (
  user_id uuid not null default signed_in_user(), -- from identity.users
  day     date not null default current_date,
  uses    int not null default 1,
  primary key (user_id, day)
);

alter table ai.daily_uses enable row level security;
create policy own_rows on ai.daily_uses using (user_id = signed_in_user());

create table identity.visitor_tries (
  network    cidr primary key,
  tries      int not null default 1,
  created_at timestamptz not null default now() -- the first of these tries
);
