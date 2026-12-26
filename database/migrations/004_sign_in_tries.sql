-- Wrong passwords, counted for each email to stop guessing. An email without an account
-- is counted too, so the answer never tells who has one.

create table identity.sign_in_tries (
  email      citext primary key,
  tries      int not null default 1,
  created_at timestamptz not null default now() -- the first of these tries
);
