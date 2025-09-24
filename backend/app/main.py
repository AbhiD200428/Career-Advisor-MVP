
import os
import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
from .services import RecommenderService, RoadmapService

MODE = os.getenv("MODE", "local")  # "gcp" or "local"

app = FastAPI(title="Career Advisor API", version="0.1.0")

# Allow browser requests from hosted frontend (and local during dev)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Quiz(BaseModel):
    interests: List[str] = []
    strengths: List[str] = []
    known_skills: List[str] = []
    alpha: float = 0.7

@app.get("/health")
def health():
    return {"status": "ok", "mode": MODE}

@app.get("/")
def index():
    return {
        "service": "career-advisor-api",
        "version": "0.1.0",
        "mode": MODE,
        "endpoints": [
            "/health",
            "/recommendations",
            "/graph",
            "/roadmap/{role_id}",
            "/meta/skills",
            "/meta/domains",
            "/meta/roles",
        ],
    }

@app.post("/recommendations")
def recommendations(q: Quiz):
    rec = RecommenderService(mode=MODE)
    out = rec.recommend(q.interests, q.strengths, q.known_skills, q.alpha)
    return {"recommendations": out}

@app.get("/graph")
def graph(alpha: float = 0.7, interests: str = "", strengths: str = "", known_skills: str = ""):
    rec = RecommenderService(mode=MODE)
    to_list = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    return rec.graph_payload(
        alpha,
        interests=to_list(interests),
        strengths=to_list(strengths),
        known_skills_names=to_list(known_skills),
    )

@app.get("/roadmap/{role_id}")
def roadmap(role_id: str, skills: str = ""):
    # skills is optional comma-separated missing skills to guide the explainer
    missing = [s.strip() for s in skills.split(",") if s.strip()]
    road = RoadmapService(mode=MODE)
    return road.generate(role_id, missing)

# --- Meta endpoints for UI dropdowns ---
@app.get("/meta/skills")
def meta_skills():
    from .storage import DataStore
    ds = DataStore(MODE)
    skills = ds.skills()["name"].dropna().drop_duplicates().sort_values().tolist()
    return {"skills": skills}

@app.get("/meta/domains")
def meta_domains():
    from .storage import DataStore
    ds = DataStore(MODE)
    domains = ds.roles()["domain"].dropna().drop_duplicates().sort_values().tolist()
    return {"domains": domains}

@app.get("/meta/roles")
def meta_roles():
    from .storage import DataStore
    ds = DataStore(MODE)
    roles = ds.roles()[["role_id","title","domain"]].to_dict(orient="records")
    return {"roles": roles}
