#!/usr/bin/env bash
export MODE=${MODE:-local}
uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}
