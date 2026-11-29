"""
server.py - Modern Production Server for SIH Support Desk
Powered by FastAPI, Uvicorn, and SQLAlchemy 2.0 with OpenAPI 3.0 Documentation.
"""

import os
import _cy_hook
import sys

PORT = int(os.environ.get('PORT', 8000))

def run(port=PORT):
    import uvicorn
    from app import app
    print("=" * 60)
    print("🚀 SIH Support Desk 3.0 (FastAPI + SQLAlchemy + Uvicorn)")
    print(f"📡 API Docs:       http://localhost:{port}/docs")
    print(f"💻 Portal:         http://localhost:{port}/")
    print(f"🛡️ Command Center: http://localhost:{port}/admin.html")
    print("=" * 60)
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    server.run()

if __name__ == '__main__':
    run()
