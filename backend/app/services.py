import os, json
import numpy as np
import pandas as pd
from typing import List, Dict, Any
from .storage import DataStore
from .vectorizers import Vectorizer


def cosine(a, b):
    a = np.array(a)
    b = np.array(b)
    denom = (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)
    return float(np.dot(a, b) / denom)


class RecommenderService:
    def __init__(self, mode: str = "local"):
        self.ds = DataStore(mode)
        self.vz = Vectorizer(mode)
        self.roles = self.ds.roles()
        self.role_skill = self.ds.role_skill()
        self.skills = self.ds.skills()

        # Build role vectors
        texts = [self._role_text(r) for _, r in self.roles.iterrows()]
        self.role_vecs = self.vz.encode(texts)

    def _role_text(self, row):
        sids = self.role_skill[self.role_skill.role_id == row.role_id]["skill_id"].tolist()
        snames = self.skills[self.skills.skill_id.isin(sids)]["name"].tolist()
        return f"{row.title}. {row.description}. Key skills: {', '.join(snames[:10])}."

    def recommend(self, interests: List[str], strengths: List[str], known_skills_names: List[str], alpha: float):
        # user vector
        query = ", ".join((interests or []) + (strengths or [])) or "student technology career"
        user_vec = self.vz.encode([query])[0]

        # known skills set
        known_ids = set(self.skills[self.skills["name"].isin(known_skills_names)]["skill_id"].tolist())

        sims = np.dot(self.role_vecs, user_vec)
        # coverage
        covs = []
        for rid in self.roles["role_id"]:
            sids = set(self.role_skill[self.role_skill.role_id == rid]["skill_id"].tolist())
            covs.append((len(sids & known_ids) / len(sids)) if len(sids) else 0.0)
        covs = np.array(covs)
        growth = self.roles["growth_index"].fillna(0.7).to_numpy()
        fit_now = 0.6 * sims + 0.4 * covs
        scores = alpha * fit_now + (1 - alpha) * growth

        order = np.argsort(scores)[::-1][:10]
        out = []
        for idx in order:
            row = self.roles.iloc[idx]
            out.append({
                "role_id": row.role_id,
                "title": row.title,
                "domain": row.domain,
                "score": float(scores[idx]),
                "similarity": float(sims[idx]),
                "skill_coverage": float(covs[idx]),
                "growth": float(growth[idx]),
            })
        return out

    def graph_payload(self, alpha: float, interests: List[str] | None = None, strengths: List[str] | None = None, known_skills_names: List[str] | None = None):
        # Build a user vector based on current quiz inputs (fallback to neutral)
        if (interests or strengths):
            query = ", ".join((interests or []) + (strengths or []))
            user_vec = self.vz.encode([query])[0]
        else:
            user_vec = np.mean(self.role_vecs[:10], axis=0)

        sims = np.dot(self.role_vecs, user_vec)
        growth = self.roles["growth_index"].fillna(0.7).to_numpy()

        # Coverage from known skills if provided; otherwise assume avg 0.3
        if known_skills_names:
            known_ids = set(self.skills[self.skills["name"].isin(known_skills_names)]["skill_id"].tolist())
            covs = []
            for rid in self.roles["role_id"]:
                sids = set(self.role_skill[self.role_skill.role_id == rid]["skill_id"].tolist())
                covs.append((len(sids & known_ids) / len(sids)) if len(sids) else 0.0)
            covs = np.array(covs)
        else:
            covs = np.full(shape=len(self.roles), fill_value=0.3, dtype=float)

        scores = alpha * (0.6 * sims + 0.4 * covs) + (1 - alpha) * growth

        top_idx = np.argsort(scores)[::-1][:60]
        # Attach scores, keep highest-score unique role_ids and trim to 30
        df_scores = self.roles.copy()
        df_scores["__score__"] = scores
        subset = df_scores.iloc[top_idx].drop_duplicates("role_id", keep="first").head(30)
        rid_list = subset["role_id"].tolist()

        # Build edges by Jaccard
        skill_map = {}
        rs = self.role_skill
        for rid in rid_list:
            s = set(rs[rs.role_id == rid]["skill_id"].tolist())
            skill_map[rid] = s

        edges = []
        for i, a in enumerate(rid_list):
            for b in rid_list[i + 1:]:
                if a == b:
                    continue
                inter = len(skill_map[a] & skill_map[b])
                union = len(skill_map[a] | skill_map[b]) or 1
                j = inter / union
                if j >= 0.2:
                    edges.append({"source": a, "target": b, "sim": round(j, 3)})

        nodes = []
        for _, r in subset.iterrows():
            nodes.append({
                "id": r.role_id,
                "title": r.title,
                "domain": r.domain,
                "score": float(r["__score__"]),
            })

        center = max(nodes, key=lambda n: n["score"])["id"] if nodes else None
        return {"nodes": nodes, "edges": edges, "center": center}


class RoadmapService:
    def __init__(self, mode: str = "local"):
        self.mode = mode
        self.ds = DataStore(mode)
        self.skills = self.ds.skills()
        self.role_skill = self.ds.role_skill()
        self.courses = self.ds.courses()
        self.course_skill = self.ds.course_skill()

    def generate(self, role_id: str, missing_skill_names: List[str] = None):
        role = self.ds.role_by_id(role_id)
        if role is None:
            return {"error": "role not found"}

        rs = self.role_skill[self.role_skill.role_id == role_id].merge(self.skills, on="skill_id", how="left").sort_values("importance", ascending=False)
        # compute missing
        if missing_skill_names:
            missing = missing_skill_names[:3]
        else:
            missing = rs["name"].head(3).tolist()

        missing_ids = rs[rs["name"].isin(missing)]["skill_id"].tolist()
        cs = self.course_skill[self.course_skill["skill_id"].isin(missing_ids)].merge(self.courses, on="course_id", how="left").sort_values("coverage", ascending=False).drop_duplicates("course_id").head(3)

        # Local or Gemini
        if self.mode == "gcp":
            from .vertex_gemini import gemini_roadmap_text
            text = gemini_roadmap_text(role, missing, cs)
        else:
            text = self._templated(role, missing, cs)

        return {
            "why_fit_and_plan": text,
            "missing_skills": missing,
            "courses": cs.to_dict(orient="records"),
        }

    def _templated(self, role_row, missing_names, course_rows):
        desc = role_row.description
        bullets = "\n".join([f"- {n}" for n in missing_names]) if missing_names else "- You already cover most core skills."

        crs_rows = []
        for _, r in course_rows.iterrows():
            title = str(r.get('title', ''))
            provider = str(r.get('provider', ''))
            weeks = str(r.get('duration_weeks', ''))
            url = str(r.get('url', ''))
            crs_rows.append(f"- {title} ({provider}, {weeks}w) - {url}")
        crs = "\n".join(crs_rows) or "- (Add courses soon)"

        return f"""Why this fits: {desc}

Focus next:
{bullets}

4-week plan:
- Week 1: Foundations - course 1 + notes
- Week 2: Tools - 2 modules + 1 mini-project
- Week 3: Project - build portfolio artifact
- Week 4: Polish - README + mock interview

Courses:
{crs}

Note: supportive guidance, not prescriptive.
"""
