#!/usr/bin/env python3
"""
Memory Graph - Run Script
Starts the FastAPI application
"""
import uvicorn
import sys
import os

# Add app to path
sys.path.insert(0, os.path.dirname(__file__))

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info"
    )
