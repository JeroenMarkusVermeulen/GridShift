"""Offline checks for GridShift. No socket, engine or existing save required."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import importlib
from fastapi import HTTPException, Response
from pydantic import ValidationError

root = Path(__file__).resolve().parent
json.loads((root / "game/GridShift.uproject").read_text(encoding="utf-8-sig"))
for py in [root/"start_unreal.py",root/"game/Content/Python/init_unreal.py"]:
    compile(py.read_bytes(),str(py),"exec")

with TemporaryDirectory() as d:
    os.environ["GRID_DB"]=str(Path(d)/"isolated.db")
    import server
    def read():
        return server.read("control",Response())
    def post(data):
        try:
            server.switch(server.Switch(**data))
            return 200
        except HTTPException as e:
            return e.status_code
        except ValidationError:
            return 422
    def hit(node):
        s=read()
        return post(dict(room=s["room"],rev=s["rev"],node=node))
    assert read()["status"]=="idle"
    s=server.start()
    assert sorted(s["route"])==list("ABCD")
    assert "route" not in server.read("field",Response())
    assert hit("Z")==422 and read()==s
    data=dict(room=s["room"],rev=0,node=s["route"][0])
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(post,[data,data]))==[200,409]
    assert len(read()["events"])==1
    assert hit(s["route"][0])==409
    assert hit(s["route"][2])==200
    before=read()
    assert before["faults"]==1
    importlib.reload(server)
    assert read()==before
    for letter in s["route"][1:]:
        assert hit(letter)==200
    assert read()["status"]=="won" and hit("A")==409
    s=server.start()
    for _ in range(3):
        assert hit(s["route"][1])==200
    assert read()["status"]=="lost"
    assert server.start()["rev"]==0
    print("PASS  Server rules, concurrent actions, storage, win and loss")

# Geometric model only. The live Unreal collision test remains separate.
src=(root/"game/Source/GridShift/RelayHall.cpp").read_text(encoding="utf-8-sig")
model=(root/"game/Source/GridShift/Sector07.cpp").read_text(encoding="utf-8-sig")
assert "FVector(-1,Y,124),{124,128,248}" in model
for fragment in ["Direction*205", "ImpactNormal.X", "Handle)<24"]:
    assert fragment in src
lanes=[-345,-115,115,345]
def clear(x,y):
    return all(max(0,abs(x+1)-62)**2+max(0,abs(y-lane)-64)**2>30**2 for lane in lanes)
for lane in lanes:
    for side in (-1,1):
        assert all(clear(x,lane+115*side) for x in range(-170,171))
        assert all(clear(170*side,y) for y in range(lane-115,lane+116))
    assert clear(-175,lane) and not clear(0,lane)
    assert ((175-63)**2+(160-114)**2)**.5<205
print("PASS  Four walkable loops and four reachable fronts in the dimension model")
