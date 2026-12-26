-- What our sentiment model thinks of the comment. Empty: no comment, or not judged yet.

alter table ai.video_feedback
  add column sentiment text check (sentiment in ('negative', 'neutral', 'positive'));
