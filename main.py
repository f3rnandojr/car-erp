from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from pymongo import MongoClient
from bson import ObjectId
import os

app = FastAPI(title="ERP Reserva de Carro", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
client = MongoClient(MONGO_URL)
db = client["car_erp"]
reservations = db["reservations"]
users_col = db["users"]

reservations.create_index([("start_dt", 1), ("end_dt", 1)])
try:
    users_col.drop_index("name_1")
except Exception:
    pass
users_col.create_index("name", unique=True, sparse=True)

# Seed admin user on first boot
if not users_col.find_one({"username": "admin"}):
    users_col.insert_one({
        "username": "admin",
        "password": "p@sswd",
        "role": "admin",
        "active": True,
    })

try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except Exception:
    pass


# ── Models ──────────────────────────────────────────────────────────────────

class ReservationIn(BaseModel):
    employee_name: str = Field(..., min_length=2, max_length=100)
    start_dt: datetime
    end_dt: datetime
    reason: str = Field(..., min_length=1, max_length=300)
    notes: Optional[str] = ""

class ReservationUpdate(BaseModel):
    km_driven: Optional[float] = None
    notes: Optional[str] = None

class UserIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)

class UserUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None

class LoginIn(BaseModel):
    username: str
    password: str


# ── Helpers ─────────────────────────────────────────────────────────────────

def fmt(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    doc["start_dt"] = doc["start_dt"].isoformat()
    doc["end_dt"] = doc["end_dt"].isoformat()
    if "created_at" in doc:
        doc["created_at"] = doc["created_at"].isoformat()
    if "closed_at" in doc and doc["closed_at"]:
        doc["closed_at"] = doc["closed_at"].isoformat()
    return doc

def fmt_user(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    if "created_at" in doc:
        doc["created_at"] = doc["created_at"].isoformat()
    return doc

def check_conflict(start: datetime, end: datetime, exclude_id: str = None):
    query = {
        "status": "active",
        "$or": [{"start_dt": {"$lt": end}, "end_dt": {"$gt": start}}],
    }
    if exclude_id:
        query["_id"] = {"$ne": ObjectId(exclude_id)}
    return reservations.find_one(query)


# ── Auth ─────────────────────────────────────────────────────────────────────

@app.post("/api/auth/login")
async def login(data: LoginIn):
    user = users_col.find_one({"username": data.username, "role": "admin", "active": True})
    if user and user.get("password") == data.password:
        return {"role": "admin", "username": data.username}
    raise HTTPException(401, "Credenciais inválidas.")


# ── Users ────────────────────────────────────────────────────────────────────

@app.get("/api/users/active")
async def get_active_users():
    docs = list(users_col.find({"active": True}).sort("name", 1))
    return [fmt_user(d) for d in docs]

@app.get("/api/users")
async def list_users():
    docs = list(users_col.find({}).sort("name", 1))
    return [fmt_user(d) for d in docs]

@app.post("/api/users", status_code=201)
async def create_user(data: UserIn):
    if users_col.find_one({"name": data.name}):
        raise HTTPException(409, "Usuário com este nome já existe.")
    doc = {"name": data.name, "active": True, "created_at": datetime.utcnow()}
    result = users_col.insert_one(doc)
    doc["_id"] = result.inserted_id
    return fmt_user(doc)

@app.patch("/api/users/{uid}")
async def update_user(uid: str, data: UserUpdate):
    doc = users_col.find_one({"_id": ObjectId(uid)})
    if not doc:
        raise HTTPException(404, "Usuário não encontrado.")
    update = {}
    if data.name is not None:
        update["name"] = data.name
    if data.active is not None:
        update["active"] = data.active
    if update:
        users_col.update_one({"_id": ObjectId(uid)}, {"$set": update})
    doc.update(update)
    doc["_id"] = ObjectId(uid)
    return fmt_user(doc)

@app.delete("/api/users/{uid}")
async def delete_user(uid: str):
    doc = users_col.find_one({"_id": ObjectId(uid)})
    if not doc:
        raise HTTPException(404, "Usuário não encontrado.")
    users_col.delete_one({"_id": ObjectId(uid)})
    return {"message": "Usuário removido."}


# ── Pages ─────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root():
    return FileResponse("templates/index.html")


# ── Reservations ──────────────────────────────────────────────────────────────

@app.get("/api/reservations")
async def list_reservations(status: str = "all"):
    now = datetime.utcnow()
    reservations.update_many(
        {"status": "active", "end_dt": {"$lt": now}},
        [{"$set": {"status": "closed", "closed_at": "$end_dt"}}],
    )
    query = {} if status == "all" else {"status": status}
    docs = list(reservations.find(query).sort("start_dt", -1).limit(200))
    return [fmt(d) for d in docs]

@app.get("/api/reservations/calendar")
async def calendar_reservations(year: int, month: int):
    from calendar import monthrange
    _, last_day = monthrange(year, month)
    start = datetime(year, month, 1)
    end = datetime(year, month, last_day, 23, 59, 59)
    docs = list(reservations.find({
        "start_dt": {"$lte": end},
        "end_dt": {"$gte": start}
    }).sort("start_dt", 1))
    return [fmt(d) for d in docs]

@app.post("/api/reservations", status_code=201)
async def create_reservation(data: ReservationIn):
    if data.end_dt <= data.start_dt:
        raise HTTPException(400, "Horário de devolução deve ser após a saída.")
    conflict = check_conflict(data.start_dt, data.end_dt)
    if conflict:
        raise HTTPException(409, f"Carro já reservado por {conflict['employee_name']} nesse período.")
    doc = data.model_dump()
    doc["status"] = "active"
    doc["created_at"] = datetime.utcnow()
    doc["km_driven"] = None
    doc["closed_at"] = None
    result = reservations.insert_one(doc)
    doc["_id"] = result.inserted_id
    return fmt(doc)

@app.get("/api/reservations/{rid}")
async def get_reservation(rid: str):
    doc = reservations.find_one({"_id": ObjectId(rid)})
    if not doc:
        raise HTTPException(404, "Reserva não encontrada.")
    return fmt(doc)

@app.patch("/api/reservations/{rid}/close")
async def close_reservation(rid: str, data: ReservationUpdate):
    doc = reservations.find_one({"_id": ObjectId(rid)})
    if not doc:
        raise HTTPException(404, "Reserva não encontrada.")
    if doc["status"] != "active":
        raise HTTPException(400, "Reserva já encerrada.")
    update = {"status": "closed", "closed_at": datetime.utcnow()}
    if data.km_driven is not None:
        update["km_driven"] = data.km_driven
    if data.notes is not None:
        update["notes"] = data.notes
    reservations.update_one({"_id": ObjectId(rid)}, {"$set": update})
    doc.update(update)
    doc["_id"] = ObjectId(rid)
    return fmt(doc)

@app.delete("/api/reservations/{rid}")
async def cancel_reservation(rid: str):
    doc = reservations.find_one({"_id": ObjectId(rid)})
    if not doc:
        raise HTTPException(404, "Reserva não encontrada.")
    if doc["status"] != "active":
        raise HTTPException(400, "Só é possível cancelar reservas ativas.")
    reservations.update_one(
        {"_id": ObjectId(rid)},
        {"$set": {"status": "cancelled", "closed_at": datetime.utcnow()}}
    )
    return {"message": "Reserva cancelada com sucesso."}

@app.get("/api/history")
async def history(limit: int = 100):
    docs = list(reservations.find(
        {"status": {"$in": ["closed", "cancelled"]}}
    ).sort("closed_at", -1).limit(limit))
    return [fmt(d) for d in docs]

@app.get("/api/check")
async def check_availability(start: str, end: str):
    try:
        s = datetime.fromisoformat(start)
        e = datetime.fromisoformat(end)
    except ValueError:
        raise HTTPException(400, "Formato de data inválido. Use ISO 8601.")
    conflict = check_conflict(s, e)
    if conflict:
        return {
            "available": False,
            "conflict": {
                "employee": conflict["employee_name"],
                "start": conflict["start_dt"].isoformat(),
                "end": conflict["end_dt"].isoformat(),
            }
        }
    return {"available": True}
