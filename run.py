"""
AutoTicket AI - Entry point launcher.
Run directly with: python run.py
"""
import uvicorn
import sys
import os

if __name__ == "__main__":
    print("=" * 70)
    print("🚀 Starting AutoTicket AI - Customer Support & Ticket Management System")
    print("🌐 Dashboard UI: http://localhost:8000")
    print("📚 Swagger Docs: http://localhost:8000/docs")
    print("📖 ReDoc:        http://localhost:8000/redoc")
    print("=" * 70)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
