-- The user picks the language of the videos for a plan, and can switch it for one lesson.

alter table learning.plans
  add column video_language text not null check (video_language ~ '^[a-z]{2}$'); -- like en or hi

-- A lesson keeps its own top 3 for each language.
alter table ai.lesson_videos
  add column language text not null,
  drop constraint lesson_videos_user_id_lesson_id_position_key,
  add unique (user_id, lesson_id, language, position);
