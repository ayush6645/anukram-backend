-- Two groups of tables. Each has its own database user, which cannot open the other group.

\getenv identity_password IDENTITY_DB_PASSWORD
\getenv learning_password LEARNING_DB_PASSWORD

create schema identity;
create schema learning;

create role identity_service login password :'identity_password';
create role learning_service login password :'learning_password';

grant usage on schema identity to identity_service;
grant usage on schema learning to learning_service;

-- Also covers tables and views made later, so no other file has to repeat this.
alter default privileges in schema identity
  grant select, insert, update, delete on tables to identity_service;
alter default privileges in schema learning
  grant select, insert, update, delete on tables to learning_service;

-- Who is signed in. The backend sets app.user_id at the start of every transaction.
create function signed_in_user() returns uuid
language sql stable
return nullif(current_setting('app.user_id', true), '')::uuid;
