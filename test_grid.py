import os, tempfile, importlib
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as d:
    os.environ["GRID_DB"]=os.path.join(d,"test.db")
    import server
    c=TestClient(server.app)
    def read():
        return c.get("/api/control").json()
    def hit(n):
        s=read()
        return c.post("/api/switch",json=dict(room=s["room"],rev=s["rev"],node=n))
    assert read()["status"]=="idle"
    assert c.post("/api/start").status_code==201
    assert c.post("/api/start").status_code==409
    s=read()
    assert sorted(s["route"])==list("ABCD")
    assert "route" not in c.get("/api/field").json()
    assert hit("Z").status_code==422
    assert c.post("/api/switch",json=dict(room="1",rev=0,node="A")).status_code==422
    assert read()==s
    def race(_):
        return c.post("/api/switch",json=dict(room=s["room"],rev=0,node=s["route"][0])).status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(race,range(2)))==[200,409]
    assert len(read()["events"])==1
    assert hit(s["route"][0]).status_code==409
    assert hit(s["route"][2]).json()["faults"]==1
    before=read()
    c.close()
    importlib.reload(server)
    c=TestClient(server.app)
    assert read()==before
    for letter in s["route"][1:]:
        assert hit(letter).status_code==200
    assert read()["status"]=="won" and hit("A").status_code==409
    s=c.post("/api/start").json()
    for _ in range(3):
        assert hit(s["route"][1]).status_code==200
    assert read()["status"]=="lost"
    assert c.post("/api/start").json()["rev"]==0
    c.close()
    print("API-tests geslaagd. Test de twee schermen nog apart.")