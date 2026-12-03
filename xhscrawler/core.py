import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from .provider import ProviderError

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 id INTEGER PRIMARY KEY, keyword TEXT NOT NULL, source TEXT NOT NULL,
 started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL,
 calls INTEGER NOT NULL DEFAULT 0, error TEXT
);
CREATE TABLE IF NOT EXISTS notes (
 run_id INTEGER NOT NULL REFERENCES runs(id), note_id TEXT NOT NULL,
 title TEXT, text TEXT, published_at TEXT, likes INTEGER, collects INTEGER,
 comments_count INTEGER, url TEXT, PRIMARY KEY(run_id,note_id)
);
CREATE TABLE IF NOT EXISTS comments (
 run_id INTEGER NOT NULL, note_id TEXT NOT NULL, comment_id TEXT NOT NULL,
 text TEXT NOT NULL, likes INTEGER, published_at TEXT,
 PRIMARY KEY(run_id,note_id,comment_id),
 FOREIGN KEY(run_id,note_id) REFERENCES notes(run_id,note_id)
);
"""


def now():
    return datetime.now(timezone.utc).isoformat()


def connect(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def collect(provider, keyword, db_path, posts=5, comments=10):
    if not keyword.strip() or not 1 <= posts <= 30 or not 0 <= comments <= 50:
        raise ValueError("Provide a keyword; posts 1–30, comments 0–50")
    initial_calls = provider.calls
    with closing(connect(db_path)) as db:
        with db:
            rid = db.execute("INSERT INTO runs(keyword,source,started_at,status) VALUES(?,?,?,?)",
                             (keyword, provider.source, now(), "running")).lastrowid
        status, error = "completed", None
        try:
            # Materialise search first, so detail requests do not interrupt search pagination.
            # Keep earlier search hits if the next page fails.
            hits = []
            try:
                for note in provider.search(keyword, posts):
                    hits.append(note)
            except ProviderError as exc:
                status, error = "partial", str(exc)
            finally:
                with db:
                    for note in hits:
                        save_note(db, rid, note)
            for note in hits:
                detail = provider.detail(note["note_id"])
                note.update({k: v for k, v in detail.items() if v is not None})
                with db:
                    save_note(db, rid, note)
                if comments:
                    for comment in provider.comments(note["note_id"], comments):
                        with db:
                            db.execute("""INSERT OR REPLACE INTO comments
                                (run_id,note_id,comment_id,text,likes,published_at)
                                VALUES(:run_id,:note_id,:comment_id,:text,:likes,:published_at)""",
                                dict(comment, run_id=rid))
        except ProviderError as exc:
            status, error = "partial", str(exc)
        except Exception as exc:
            status, error = "failed", type(exc).__name__
            raise
        finally:
            with db:
                db.execute("UPDATE runs SET finished_at=?, status=?, calls=?, error=? WHERE id=?",
                           (now(), status, provider.calls-initial_calls, error, rid))
        return dataset(db_path, rid)


def save_note(db, rid, note):
    db.execute("""INSERT OR REPLACE INTO notes
        (run_id,note_id,title,text,published_at,likes,collects,comments_count,url)
        VALUES(:run_id,:note_id,:title,:text,:published_at,:likes,:collects,:comments_count,:url)""",
        dict(note, run_id=rid))


def dataset(path, run_id=None):
    path = Path(path)
    if not path.is_file():
        raise ValueError("No matching collection run")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if run_id is None:
            row = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        else:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("No matching collection run")
        rid = row["id"]
        return {"run": dict(row),
                "notes": [dict(r) for r in db.execute("SELECT * FROM notes WHERE run_id=? ORDER BY note_id", (rid,))],
                "comments": [dict(r) for r in db.execute("SELECT * FROM comments WHERE run_id=? ORDER BY note_id,comment_id", (rid,))]}
