import os
from dotenv import load_dotenv
from pymongo import AsyncMongoClient

load_dotenv()
client = AsyncMongoClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
                          serverSelectionTimeoutMS=5000, timeoutMS=8000)
_db = client[os.getenv("DATABASE_NAME", "WarehouseDB")]
orders, users, counters = _db.orders, _db.users, _db.counters
