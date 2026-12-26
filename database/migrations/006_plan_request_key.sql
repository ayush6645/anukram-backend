-- The page sends one key with each new plan. A double click sends the same key, so it cannot save two plans.

alter table learning.plans
  add column request_key uuid not null default gen_random_uuid(),
  add unique (user_id, request_key);
