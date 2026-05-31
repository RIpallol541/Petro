"""Pytest config for orders."""
import os
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://orders:orders@localhost:5432/orders_test")
