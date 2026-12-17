"""GridShift — one local game room, with a durable event log."""
import os
import random
import sqlite3
import time
from contextlib import contextmanager, closing
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).parent
DB = os.getenv("GRID_DB", str(ROOT / "grid.db"))
app = FastAPI(title="GridShift", version="2.0")

@contextmanager
def transaction():
    with closing(sqlite3.connect(DB, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        yield db

with transaction() as db:
    db.execute("CREATE TABLE IF NOT EXISTS rounds(id INTEGER PRIMARY KEY, route TEXT, step INTEGER DEFAULT 0, faults INTEGER DEFAULT 0)")
    # Existing classrooms keep their rounds and history after upgrading.
    cols = {r["name"] for r in db.execute("PRAGMA table_info(rounds)")}
    for column, kind in (("solo","INTEGER DEFAULT 0"),("started","INTEGER"),("finished","INTEGER")):
        if column not in cols:
            db.execute(f"ALTER TABLE rounds ADD COLUMN {column} {kind}")
    db.execute("""CREATE TABLE IF NOT EXISTS events(
        room INTEGER REFERENCES rounds(id), rev INTEGER, node TEXT, ok INTEGER,
        stamp TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(room,rev))""")

class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    room: int = Field(gt=0, le=2147483647)
    rev: int = Field(ge=0, le=2147483647)
    node: Literal["A","B","C","D"]

def state(db, control=False):
    row = db.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return dict(sector=7, room=0, step=0, faults=0, rev=0, active="", status="idle", events=[], solo=False, target="", started=0, duration=0)
    room, route, step, faults = (row[k] for k in ("id","route","step","faults"))
    result = dict(room=room, step=step, faults=faults, rev=step+faults,
                  active=route[:step], status="won" if step==4 else "lost" if faults==3 else "live")
    result.update(sector=7, solo=bool(row["solo"]), target="", started=row["started"] or 0, duration=0)
    if row["started"] and row["finished"]:
        result["duration"] = max(0, row["finished"] - row["started"])
    if row["solo"] and result["status"]=="live":
        result["target"]=route[step]
    if control:
        result["route"] = route
        result["events"] = [dict(e) for e in db.execute(
            "SELECT rev,node,ok,stamp FROM events WHERE room=? ORDER BY rev DESC",(room,))]
    return result

@app.get("/api/{view}")
def read(view: Literal["control","field"], response: Response):
    response.headers["Cache-Control"] = "no-store"
    with transaction() as db:
        return state(db, view=="control")

@app.post("/api/start", status_code=201)
def start(solo: bool = False):
    with transaction() as db:
        if state(db)["status"]=="live":
            raise HTTPException(409,"Maak eerst de lopende ronde af.")
        db.execute("INSERT INTO rounds(route,solo,started) VALUES(?,?,?)",
                   ("".join(random.sample("ABCD",4)), int(solo), int(time.time()*1000)))
        return state(db, not solo)

@app.post("/api/switch")
def switch(action: Switch):
    with transaction() as db:
        s = state(db, True)
        if (s["room"],s["rev"],s["status"]) != (action.room,action.rev,"live"):
            raise HTTPException(409,"De ronde is gewijzigd. Lees de stand opnieuw.")
        if action.node in s["active"]:
            raise HTTPException(409,"Dit station is al actief.")
        ok = int(action.node == s["route"][s["step"]])
        db.execute("INSERT INTO events(room,rev,node,ok) VALUES(?,?,?,?)",
                   (action.room,action.rev+1,action.node,ok))
        db.execute("UPDATE rounds SET step=step+?, faults=faults+? WHERE id=?",
                   (ok,1-ok,action.room))
        if s["step"]+ok == 4 or s["faults"]+1-ok == 3:
            db.execute("UPDATE rounds SET finished=? WHERE id=?", (int(time.time()*1000),action.room))
        return state(db)

app.mount("/", StaticFiles(directory=ROOT/"web",html=True))

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=int(os.getenv("GRID_PORT","8741")),access_log=False)
