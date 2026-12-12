"""SQLite configuration and experiment archive."""
import json
import os
import sqlite3
from pathlib import Path
from contextlib import closing

DB=Path(os.environ.get("RESTAURANT_DB",Path(__file__).resolve().parents[1]/"data"/"restaurant.sqlite3"))

def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=15)
    db.execute("""CREATE TABLE IF NOT EXISTS artifact (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
        payload TEXT NOT NULL, saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(kind,name))""")
    return db

def save(kind,name,payload,overwrite=False):
    with closing(connect()) as db, db:
        if overwrite:
            db.execute("""INSERT INTO artifact(kind,name,payload) VALUES(?,?,?)
                          ON CONFLICT(kind,name) DO UPDATE SET payload=excluded.payload,
                          saved_at=CURRENT_TIMESTAMP""",(kind,name,json.dumps(payload)))
        else:
            db.execute("INSERT INTO artifact(kind,name,payload) VALUES(?,?,?)",(kind,name,json.dumps(payload)))
        row=db.execute("SELECT id FROM artifact WHERE kind=? AND name=?",(kind,name)).fetchone()
    return dict(id=row[0],name=name,kind=kind,payload=payload)

def list_items(kind):
    with closing(connect()) as db:
        return [dict(id=i,name=n,saved_at=t,payload=json.loads(p))
                for i,n,t,p in db.execute("SELECT id,name,saved_at,payload FROM artifact WHERE kind=? ORDER BY name",(kind,))]
