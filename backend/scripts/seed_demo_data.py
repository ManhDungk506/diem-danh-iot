"""
Script hỗ trợ nạp lại toàn bộ dữ liệu mẫu (Demo Data)
Chạy: python scripts/seed_demo_data.py
"""
import sys
import os

# Thêm thư mục backend vào sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.init_db import init_db
from app.db.database import SessionLocal, Base, engine

def seed():
    print("Dropping existing tables and rebuilding schema...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    print("Seeding demo data...")
    init_db()
    print("Successfully seeded demo data!")

if __name__ == "__main__":
    seed()
