"""Download model weights into HF_HOME."""
from app import engine

engine._load()  # loading is what guarantees every file the API needs is cached
print("Models ready.")
