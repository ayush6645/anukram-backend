-- The AI writes one summary for each video, and everyone who gets this video sees the same one.

alter table ai.videos add column summary jsonb; -- paragraphs, and points with their second; empty until someone opens it
