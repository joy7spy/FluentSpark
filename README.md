# FluentSpark ✨ — English learning platform (Django + MySQL + Gemini)

Reading, vocabulary + spaced-repetition flashcards, grammar lessons & quizzes, listening, writing, speaking,
Gemini AI tutor, AI writing assistant, AI quiz generator, AI learning plans, AI conversation practice,
progress/streaks/achievements, anonymous **SparkSpace** community (posts, comments, replies, reactions,
reporting + moderation), notifications, bookmarks and settings.

## 1. Install prerequisites (Windows)
1. **Python 3.10+** from https://www.python.org/downloads/ — tick **"Add python.exe to PATH"** in the installer.
2. **MySQL 8** (MySQL Installer: https://dev.mysql.com/downloads/installer/) or XAMPP/MariaDB. Remember the root password.
   *(Want to skip MySQL for a first look? Set `DB_ENGINE=sqlite` in `.env` — see step 4.)*

## 2. Unzip and open a terminal
Unzip the project, open the folder in File Explorer, click the address bar, type `cmd`, press Enter. Then:
```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Create the MySQL database
Open **MySQL Command Line Client** (or MySQL Workbench) and run:
```sql
CREATE DATABASE fluentspark CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'fluent_user'@'localhost' IDENTIFIED BY 'choose_a_password';
GRANT ALL PRIVILEGES ON fluentspark.* TO 'fluent_user'@'localhost';
FLUSH PRIVILEGES;
```

## 4. Configure `.env`
```bat
copy .env.example .env
notepad .env
```
Fill in `DB_USER`, `DB_PASSWORD`, a random `DJANGO_SECRET_KEY`, and your `GEMINI_API_KEY` (next section).
Keep `DB_HOST=127.0.0.1`.

## 5. Gemini API configuration
* Put your key in `.env` as `GEMINI_API_KEY=...` — **the key is never written in source code** and `.env` is git-ignored.
* Never share the key publicly. If it was pasted anywhere public (including a chat), create a new key and revoke the old one
  in Google AI Studio (https://aistudio.google.com/apikey) / Google Cloud Console → APIs & Services → Credentials.
* Default model: `GEMINI_MODEL=gemini-2.5-flash`. If your key can't use it, change the model name.
* `GEMINI_BACKEND=auto` tries the Google AI Studio endpoint first, then Vertex AI Express endpoint (for `AQ.`-style keys).
* Test your setup any time:
```bat
python manage.py check_gemini
```
It prints "Gemini says: FluentSpark connection OK" when everything works, or a clear error message.

## 6. Create tables, load content, create admin
```bat
python manage.py migrate
python manage.py seed_content
python manage.py createsuperuser
```
`seed_content` loads 8 articles, ~40 vocabulary words, 6 grammar lessons, 13 quizzes, 4 listening exercises,
6 writing prompts and 6 speaking prompts (safe to re-run).

## 7. Run
```bat
python manage.py runserver
```
Open http://127.0.0.1:8000 → **Create an account**. Admin panel: http://127.0.0.1:8000/admin/

## Moderators
Staff users (`is_staff`) can open **SparkSpace → Moderation**. You can also create a group named `Moderators`
in the admin and add users to it. Content reported by 3 different people is auto-hidden until reviewed.

## Run the automated tests
```bat
python manage.py test
```
(26 tests; AI calls are mocked so no API key is needed.)

## Troubleshooting
| Problem | Fix |
|---|---|
| `Can't connect to MySQL server` | Start the MySQL service (Win+R → `services.msc` → MySQL80 → Start); check `DB_USER/DB_PASSWORD/DB_HOST` in `.env`. |
| `Access denied for user` | Re-run the `CREATE USER/GRANT` SQL with the same password as in `.env`. |
| `python` not found | Reinstall Python with "Add to PATH" ticked, reopen the terminal. |
| AI says "not configured" | `GEMINI_API_KEY` missing/placeholder in `.env`; restart the server after editing. |
| AI says "Gemini error: …" | Run `python manage.py check_gemini`; verify key, model name and internet. |
| Speaking microphone doesn't work | Use Chrome or Edge on `localhost`, allow the microphone; or type your answer. |

## Project layout
`config/` settings & URLs · `accounts/` auth, profiles, settings · `core/` dashboard, progress, XP/streaks, achievements,
notifications, bookmarks, search · `learning/` reading, vocab, grammar, quizzes, listening, writing, speaking + seed data ·
`tutor/` Gemini client, AI chat, conversation, writing assistant, quiz generator, learning plans · `community/` SparkSpace ·
`templates/`, `static/`.

## Known limitations (honest notes)
* Listening uses your browser's built-in text-to-speech (no audio files); speaking recognition uses the browser Web Speech API
  (Chrome/Edge). Pronunciation is judged from the transcript, not the raw audio.
* Gemini calls were verified with mocked responses in tests; a live call needs your key and internet (use `check_gemini`).
* Password-reset emails print to the terminal (console backend). Configure SMTP in `settings.py` for real email.
* SparkSpace anonymity: other users only see an alias; staff can see authorship in the admin panel for safety.
* Development server only — for production set `DJANGO_DEBUG=False`, a strong secret key and use a real WSGI server.
