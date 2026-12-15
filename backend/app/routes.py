import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from . import database as db
from .models import NEXT, STATUSES, Login, OrderEdit, OrderIn, StatusChange
from .security import check_pw, current_user, make_token, require

router = APIRouter(prefix="/api")
HIDE = {"_id": 0}
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

@router.get("/health")
async def health():
    try:
        await db.client.admin.command("ping")
        state = "reachable"
    except PyMongoError:
        state = "unreachable"
    return {"api": "running", "database": state}

@router.post("/login")
async def login(body: Login):
    user = await db.users.find_one({"username": body.username})
    if not user or not check_pw(body.password, user["password"]):
        raise HTTPException(401, "Wrong username or password")
    return {"token": make_token(user["username"], user["role"]), "username": user["username"], "role": user["role"]}

@router.get("/stats")
async def stats(user=Depends(current_user)):
    counts = {s: await db.orders.count_documents({"status": s}) for s in STATUSES}
    return {**counts, "Total": sum(counts.values())}

@router.get("/orders")
async def list_orders(status: str = "", search: str = "", page: int = Query(1, ge=1),
                      limit: int = Query(10, ge=1, le=100), user=Depends(current_user)):
    query = {}
    if status in STATUSES:
        query["status"] = status
    if search:
        rx = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"customerName": rx}, {"product": rx}] + ([{"orderId": int(search)}] if search.isdigit() else [])
    total = await db.orders.count_documents(query)
    cur = db.orders.find(query, {"_id": 0, "history": 0}).sort("orderId", -1).skip((page - 1) * limit).limit(limit)
    return {"data": await cur.to_list(None), "page": page, "limit": limit, "total": total}

@router.get("/orders/{orderId}")
async def get_order(orderId: int, user=Depends(current_user)):
    doc = await db.orders.find_one({"orderId": orderId}, HIDE)
    if not doc:
        raise HTTPException(404, "Order not found")
    return doc

@router.post("/orders", status_code=201)
async def create_order(order: OrderIn, user=Depends(require("admin", "staff"))):
    seq = await db.counters.find_one_and_update({"_id": "orders"}, {"$inc": {"seq": 1}},
                                                upsert=True, return_document=ReturnDocument.AFTER)
    t = now()
    doc = {**order.model_dump(), "orderId": 1000 + seq["seq"], "status": "Packing", "createdAt": t,
           "updatedAt": t, "createdBy": user["username"],
           "history": [{"status": "Packing", "by": user["username"], "at": t, "note": "Order created"}]}
    await db.orders.insert_one(doc)
    doc.pop("_id", None)
    return doc

@router.put("/orders/{orderId}")
async def edit_order(orderId: int, changes: OrderEdit, user=Depends(require("admin", "staff"))):
    data = changes.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(400, "No fields to update")
    doc = await db.orders.find_one_and_update({"orderId": orderId}, {"$set": {**data, "updatedAt": now()}},
                                              projection=HIDE, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(404, "Order not found")
    return doc

@router.patch("/orders/{orderId}/status")
async def change_status(orderId: int, change: StatusChange, user=Depends(require("admin", "staff"))):
    order = await db.orders.find_one({"orderId": orderId}, HIDE)
    if not order:
        raise HTTPException(404, "Order not found")
    if change.status not in NEXT[order["status"]]:
        raise HTTPException(400, f"Cannot move from {order['status']} to {change.status}")
    if change.status == "Exception" and not change.note:
        raise HTTPException(400, "A note is required when reporting an exception")
    t = now()
    entry = {"status": change.status, "by": user["username"], "at": t, "note": change.note}
    doc = await db.orders.find_one_and_update(
        {"orderId": orderId, "status": order["status"]},  # fails if someone else changed it first
        {"$set": {"status": change.status, "updatedAt": t}, "$push": {"history": entry}},
        projection=HIDE, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(409, "Order was changed by someone else. Reload and try again")
    return doc

@router.delete("/orders/{orderId}")
async def delete_order(orderId: int, user=Depends(require("admin"))):
    result = await db.orders.delete_one({"orderId": orderId})
    if not result.deleted_count:
        raise HTTPException(404, "Order not found")
    return {"message": f"Order {orderId} deleted"}
