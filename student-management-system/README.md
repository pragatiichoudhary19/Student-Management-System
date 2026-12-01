# Student Management System

A full-stack admin app for registering and managing students.
**Stack:** HTML5, CSS3, vanilla JavaScript, Python Flask, SQLite. It uses no frontend frameworks, CDNs or paid services.

## Features
- **Dashboard:** total, active, inactive and new-in-30-days counts, recently added students, students by course
- **CRUD:** add, view, edit and delete (with a confirmation dialog)
- **Validation:** in the browser and again on the server; unique roll number and email
- **Search, filter, sort:** by name or roll number; by course, year and status; A-Z, Z-A, roll number, newest
- **UI:** responsive sidebar layout, table that becomes cards on smaller screens, loading and empty states, toasts

## Installation and running
Requires **Python 3.9+** and a current browser (Chrome/Edge 116+, Firefox 124+, Safari 17.4+).

```bash
cd student-management-system/backend

python -m venv venv
# Windows (PowerShell):  venv\Scripts\Activate.ps1
# Windows (cmd):         venv\Scripts\activate.bat
# macOS / Linux:         source venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. Stop the server with `Ctrl+C`.
Use `python3` if `python` is not found. Do not open the HTML files directly: Flask serves both the pages and the API.

| Setting (environment variable) | Default |
|---|---|
| `PORT` | `5000` (on macOS, AirPlay may occupy it; use `5001`) |
| `STUDENT_DB_PATH` | `database/students.db` |

## Database and sample data
`database/students.db` holds 8 fictional students. If the file is missing, it is re-created with them on startup.
Your changes persist across restarts, and deleted samples do not come back.
**To reset:** stop the server, delete `database/students.db`, and start it again.

| Column | Type | Rules |
|---|---|---|
| id | INTEGER | primary key, auto-increment |
| full_name, branch, address, course, phone | TEXT | required |
| roll_number, email | TEXT | required, unique, case-insensitive |
| year | INTEGER | 1-5 |
| semester | INTEGER | 1-10 |
| gender | TEXT | Male, Female, Other, Prefer not to say |
| status | TEXT | Active (default) or Inactive |
| created_at, updated_at | TEXT | UTC timestamps |

## Validation rules
| Field | Rule |
|---|---|
| Full name | 2-100 characters: letters (any language), spaces, `. ' -` |
| Roll number | 2-20 characters: letters, digits, `-`, `/`; saved in upper case |
| Email | standard `name@domain.tld` format; saved in lower case |
| Phone | 10-15 digits, optional leading `+`; spaces, brackets and hyphens are removed |
| Branch / Address | 2-80 / 5-300 characters |
| Year and semester | the semester must belong to the year (year 2 means semester 3 or 4) |

A duplicate is a record with an existing **roll number or email**. Phone numbers may be shared (for example, a family number).

## REST API
| Method | Endpoint | Purpose | Success | Errors |
|---|---|---|---|---|
| GET | `/api/students` | list students | 200 | 400 |
| GET | `/api/students/{id}` | one student | 200 | 404 |
| POST | `/api/students` | register | 201 | 400, 409, 415 |
| PUT | `/api/students/{id}` | update (send all fields; omitted status means Active) | 200 | 400, 404, 409, 415 |
| DELETE | `/api/students/{id}` | delete | 200 | 404 |
| GET | `/api/stats` | dashboard figures | 200 | |

Any endpoint can return 500 if the server or database fails.
List query parameters: `search`, `course`, `year`, `status`, `sort` (`name_asc`, `name_desc`, `roll_asc`, `newest`).

Example body:
```json
{"full_name": "Test Student", "roll_number": "TS2026001", "email": "test@example.com",
 "phone": "9876543210", "course": "B.Tech", "branch": "Computer Science",
 "year": 2, "semester": 3, "gender": "Other", "address": "1 Test Street, Indore", "status": "Active"}
```

Responses:
```json
{"success": true, "data": {}, "message": "Test Student was registered."}
{"success": false, "message": "Please correct the highlighted fields.", "errors": {"email": "..."}}
```

## Project structure
```
student-management-system/
├── frontend/
│   ├── index.html          Dashboard
│   ├── students.html       Records, search, dialogs
│   ├── css/style.css
│   └── js/
│       ├── app.js          API client, toasts, sidebar, dashboard
│       ├── students.js     CRUD, search, filters
│       └── validation.js   Browser-side rules
├── backend/
│   ├── app.py              App factory, static files, error handlers
│   ├── database.py         Connection, schema, sample data
│   ├── models.py           Server-side rules and SQL queries
│   ├── routes.py           REST endpoints
│   ├── test_api.py         Automated API tests
│   └── requirements.txt
├── database/students.db
├── README.md
└── .gitignore
```
To add a course, update `COURSES` in `models.py` **and** `OPTIONS.course` in `validation.js`.

## Tests
```bash
cd backend
python -m unittest -v test_api
```
The tests use temporary databases, so your data is not touched.

## Security notes and limits
- SQL values are parameterized; sort options are whitelisted; user data is inserted into pages as text, not HTML.
- There is **no login**. The app is for local use: it binds to `127.0.0.1` with debug mode off.
  Before putting it online, add authentication and CSRF protection, use a production WSGI server and HTTPS.
- The list is not paginated, which suits small datasets.
- `database/*.db` is git-ignored so that student data is not committed by accident.
