# anukram-backend

anukram turns a topic into a study plan with videos, summaries, quizzes and answers from the video itself.

| Folder | What it does |
|---|---|
| `services/identity-service` | Sign up, sign in, and who is signed in |
| `services/learning-service` | Plans, lessons and notes |
| `services/ai-service` | Everything with AI and YouTube. Only this one has their keys |
| `database` | PostgreSQL tables, in numbered files, and a test that users reach only their own rows |
| `try` | Starts the database and the services on a Windows computer, without Docker |

## Start

1. Copy each `.env.example` to `.env` and fill it in. `.env` is private and never goes into git.
2. In each service: `python -m venv .venv`, then `.venv/Scripts/pip install -r requirements-dev.txt`.
3. In `services/ai-service`: `.venv/Scripts/python get_model.py`.
4. `services/ai-service/.venv/Scripts/python.exe try/start.py`
5. The website is in its own repo, [anukram-web](https://github.com/ayush6645/anukram-web). Start it as its README says, and open http://localhost:3400.

## Test

With the database running, in each service: `.venv/Scripts/python -m pytest`. The tests never call Google or YouTube.
GitHub runs all of them for every pull request (`.github/workflows/checks.yml`).

The drawings made before the first line of code are in [anukram-design](https://github.com/ayush6645/anukram-design).

## Licence

The code is under the [MIT licence](LICENSE). The anukram name and logo are not part of it.
