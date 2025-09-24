import os
import json
import requests
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


# Default to local compose mapping if not set
API_URL = os.getenv("API_URL", "http://localhost:9000")

st.set_page_config(page_title="Career Advisor (GCP MVP)", layout="wide")
st.title("Career Advisor — GCP‑Native MVP")

# Sidebar quiz controls
st.sidebar.header("Quiz")
alpha = st.sidebar.slider("Fit vs Growth", 0.0, 1.0, 0.7, 0.05)

# Load dropdown options from backend
def fetch_json(path, default):
    try:
        r = requests.get(f"{API_URL}{path}", timeout=30)
        return r.json()
    except Exception:
        return default

meta_sk = fetch_json("/meta/skills", {"skills": []})
meta_dom = fetch_json("/meta/domains", {"domains": []})

skills_options = meta_sk.get("skills", [])
domain_options = meta_dom.get("domains", [])

interests = st.sidebar.multiselect("Interests (domains)", options=domain_options, default=domain_options[:2] if domain_options else ["data","cloud"])
strengths = st.sidebar.multiselect("Strengths (domains)", options=domain_options, default=domain_options[1:3] if len(domain_options) > 2 else ["python","sql"])
known_skills = st.sidebar.multiselect("Known skills", options=skills_options, default=[])
extra_interest = st.sidebar.text_input("Add interest (free text)", "")
extra_strength = st.sidebar.text_input("Add strength (free text)", "")

if st.sidebar.button("Get recommendations"):
    payload = {
        "interests": [*interests, *([extra_interest] if extra_interest.strip() else [])],
        "strengths": [*strengths, *([extra_strength] if extra_strength.strip() else [])],
        "known_skills": known_skills,
        "alpha": alpha,
    }
    r = requests.post(f"{API_URL}/recommendations", json=payload, timeout=60)
    st.session_state["recs"] = r.json().get("recommendations", [])

tab_recs, tab_graph = st.tabs(["Recommendations", "Career Graph"])

with tab_recs:
    recs = st.session_state.get("recs", [])
    if recs:
        st.subheader("Top Recommendations")
        st.dataframe(pd.DataFrame(recs))

        titles = [r["title"] for r in recs]
        pick = st.selectbox("Select a role for roadmap", titles)
        rid = next(r["role_id"] for r in recs if r["title"] == pick)

        if st.button("Generate roadmap"):
            rr = requests.get(f"{API_URL}/roadmap/{rid}", timeout=60)
            st.markdown(rr.json().get("why_fit_and_plan", "(no text)"))
    else:
        st.info("Fill the quiz and click 'Get recommendations'.")

with tab_graph:
    st.subheader("Career Space Graph")
    st.caption("White + blue theme. Bigger nodes = better match.")
    col1, col2 = st.columns([1, 3])
    with col1:
        g_alpha = st.slider("Graph alpha (fit vs growth)", 0.0, 1.0, float(alpha), 0.05, key="graph_alpha")
        color_mode = st.selectbox("Color mode", ["By domain", "By score"], index=0)
        reload_btn = st.button("Reload graph")

    # Build a cache key that changes when quiz selections change
    _interests = [*interests]
    if extra_interest.strip():
        _interests.append(extra_interest.strip())
    _strengths = [*strengths]
    if extra_strength.strip():
        _strengths.append(extra_strength.strip())
    _known = known_skills

    cache_key = (
        round(g_alpha, 3),
        tuple(sorted(_interests)),
        tuple(sorted(_strengths)),
        tuple(sorted(_known)),
    )

    if reload_btn or st.session_state.get("graph_cache_key") != cache_key:
        try:
            params = {
                "alpha": g_alpha,
                "interests": ",".join(_interests),
                "strengths": ",".join(_strengths),
                "known_skills": ",".join(_known),
            }
            resp = requests.get(f"{API_URL}/graph", params=params, timeout=60)
            gp = resp.json()
            st.session_state["graph_payload"] = gp
            st.session_state["graph_cache_key"] = cache_key
        except Exception as e:
            st.error(f"Failed to load graph: {e}")
            gp = None
    else:
        gp = st.session_state.get("graph_payload")

    if gp and gp.get("nodes"):
        nodes = gp["nodes"]
        edges = gp.get("edges", [])
        center = gp.get("center")

        scores = [n.get("score", 0.0) for n in nodes]
        mn, mx = (min(scores), max(scores)) if scores else (0.0, 1.0)
        def scale(v: float) -> float:
            if mx - mn < 1e-9:
                return 20.0
            return 10.0 + 30.0 * ((v - mn) / (mx - mn))

        # 1) Color palettes
        def domain_color(domain: str) -> str:
            d = (domain or '').lower()
            if 'ai' in d or 'ml' in d:
                return '#1d4ed8'  # blue-700
            if 'data' in d:
                return '#2563eb'  # blue-600
            if 'cloud' in d or 'infra' in d or 'devops' in d:
                return '#3b82f6'  # blue-500
            if 'security' in d:
                return '#60a5fa'  # blue-400
            if 'iot' in d or 'hardware' in d or 'robot' in d:
                return '#93c5fd'  # blue-300
            if 'program' in d or 'software' in d or 'developer' in d:
                return '#60a5fa'  # blue-400
            return '#2563eb'      # default blue-600

        def score_color(score: float) -> str:
            # Interpolate between light blue (#bfdbfe) and deep blue (#1e3a8a)
            def hex_to_rgb(h):
                h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) for i in (0,2,4))
            def rgb_to_hex(rgb):
                return '#%02x%02x%02x' % rgb
            c0 = hex_to_rgb('bfdbfe')
            c1 = hex_to_rgb('1e3a8a')
            t = 0.0 if mx-mn < 1e-9 else (score - mn) / (mx - mn)
            r = int(c0[0] + (c1[0]-c0[0])*t)
            g = int(c0[1] + (c1[1]-c0[1])*t)
            b = int(c0[2] + (c1[2]-c0[2])*t)
            return rgb_to_hex((r,g,b))

        # Build a legend of domains -> colors
        st.markdown("**Legend**")
        if color_mode == "By domain":
            unique_domains = []
            for n in nodes:
                dom = n.get('domain') or 'Other'
                if dom not in unique_domains:
                    unique_domains.append(dom)
            for d in unique_domains[:8]:
                c = domain_color(d)
                st.markdown(f"<div style='display:flex;align-items:center;margin:2px 0'>"
                            f"<span style='display:inline-block;width:14px;height:14px;background:{c};border-radius:7px;margin-right:6px'></span>"
                            f"<span style='color:#0f172a'>{d}</span></div>", unsafe_allow_html=True)
        else:
            st.markdown("""
                <div style='width:100%;margin:6px 0;'>
                  <div style='height:12px;background: linear-gradient(90deg,#bfdbfe,#1e3a8a); border-radius:6px'></div>
                  <div style='display:flex;justify-content:space-between;color:#0f172a;font-size:12px'>
                    <span>lower fit</span><span>higher fit</span>
                  </div>
                </div>
            """, unsafe_allow_html=True)

        vis_nodes = []
        for n in nodes:
            color = domain_color(n.get("domain")) if color_mode == "By domain" else score_color(n.get("score", 0.0))
            vis_nodes.append({
                "id": n.get("id"),
                "label": n.get("title"),
                "value": scale(n.get("score", 0.0)),
                "title": f"{n.get('title')}\nScore: {n.get('score', 0.0):.3f}",
                "color": {"background": color, "border": color, "highlight": {"background": color, "border": color}},
                "font": {"color": "#0f172a", "size": 16},
            })

        vis_edges = [{"from": e.get("source"), "to": e.get("target"), "color": {"color": "#bfdbfe"}} for e in edges]

        # 2) Add a "You" node at the center connected to all roles
        you_color = '#1e3a8a'  # blue-900
        you_node = {
            "id": "YOU",
            "label": "You",
            "value": 50,
            "color": {"background": you_color, "border": you_color, "highlight": {"background": you_color, "border": you_color}},
            "font": {"color": "#ffffff", "size": 18},
            "x": 0, "y": 0, "fixed": True
        }
        vis_nodes.append(you_node)

        # Connect YOU to every role with width scaled by role score
        def width_scale(v: float) -> float:
            if mx - mn < 1e-9:
                return 2.0
            # 1..6
            return 1.0 + 5.0 * ((v - mn) / (mx - mn))
        vis_edges_you = [{
            "from": "YOU",
            "to": n.get("id"),
            "color": {"color": "#bfdbfe"},
            "value": width_scale(n.get("score", 0.0))
        } for n in nodes]
        vis_edges.extend(vis_edges_you)

        html = f'''
        <html>
        <head>
          <meta charset="utf-8" />
          <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
          <style>
            body {{ background: #ffffff; margin: 0; }}
            #mynetwork {{ width: 100%; height: 650px; background: #ffffff; border: 1px solid #e5e7eb; }}
          </style>
        </head>
        <body>
          <div id="mynetwork"></div>
          <script>
            (function init() {{
              const boot = () => {{
                try {{
                  const nodes = new vis.DataSet({json.dumps(vis_nodes)});
                  const edges = new vis.DataSet({json.dumps(vis_edges)});
                  const container = document.getElementById('mynetwork');
                  const data = {{ nodes: nodes, edges: edges }};
                  const options = {{
                    autoResize: true,
                    nodes: {{ shape: 'dot' }},
                    layout: {{ improvedLayout: true }},
                    physics: {{
                      enabled: true,
                      barnesHut: {{ gravitationalConstant: -3000, centralGravity: 0.3, springLength: 120, springConstant: 0.02 }}
                    }},
                    interaction: {{ hover: true, tooltipDelay: 100 }}
                  }};
                  new vis.Network(container, data, options);
                }} catch (e) {{
                  console.error('vis render error', e);
                }}
              }};
              if (window.vis && window.vis.Network) {{
                boot();
              }} else {{
                let tries = 0;
                const timer = setInterval(() => {{
                  tries++;
                  if (window.vis && window.vis.Network) {{
                    clearInterval(timer);
                    boot();
                  }}
                  if (tries > 100) clearInterval(timer);
                }}, 50);
              }}
            }})();
          </script>
        </body>
        </html>
        '''
        with col2:
            components.html(html, height=670, scrolling=False)
    else:
        st.info("No graph data yet. Click Reload graph.")

st.caption(f"API: {API_URL}")
