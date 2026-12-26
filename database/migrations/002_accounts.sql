-- Who the user is, and where they are signed in.

create extension citext; -- capital letters in an email do not matter

create table identity.users (
  id            uuid primary key default gen_random_uuid(),
  email         citext not null unique,
  name          text not null check (length(name) between 1 and 80),
  password_hash text not null,
  created_at    timestamptz not null default now()
);

create table identity.sessions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references identity.users on delete cascade,
  token_hash text not null unique, -- a hash, never the cookie itself
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);

create index on identity.sessions (user_id);

-- Read on every request. No row for a cookie means: not signed in.
create view identity.active_sessions as
select s.token_hash, u.id as user_id, u.name, u.email
from identity.sessions s
join identity.users u on u.id = s.user_id
where s.expires_at > now();
