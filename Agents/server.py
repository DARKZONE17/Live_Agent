"""
NeuralDesk backend.

Reads Agents.ipynb directly, so the website always mirrors the notebook:
  * every agent created with create_agent(...)  -> shown as an agent card
  * every tool that agent was built with        -> shown as a tool chip
  * the model (variable `llm`) and the greeting (tool_greeting_tool)

Edit the notebook, save it, and the website picks the change up within
a few seconds (no restart needed).

Run:   pip install fastapi uvicorn   (plus the notebook's own packages)
       uvicorn server:app --reload --port 8000
Open:  http://localhost:8000

Optional: add a cell to the notebook to customise how agents look on the site
(every key is optional):

    AGENT_META = {
        "my_agents": {
            "name": "JARVIS Agent",
            "desc": "What this agent does.",
            "greeting": "Hello sir how are you?",
            "tips": ["What is an LLM?", "Tell me about NovaSphere"],
            "icon": "fa-robot",          # any Font Awesome solid icon
            "color": "#a58aff",
        }
    }
"""
import json
import re
import threading
import time
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
NOTEBOOK = HERE / "Agents.ipynb"

PALETTE = ["#a58aff", "#6d9cff", "#4cdaa0", "#f2c66c", "#ff8fa3", "#5fd3e8"]
ICON_RULES = [  # keyword in tool name/description -> Font Awesome icon
    (("wiki",), "fa-book-open"),
    (("arxiv", "paper", "scien"), "fa-flask"),
    (("weather",), "fa-cloud-sun"),
    (("duckduckgo", "search", "web"), "fa-magnifying-glass"),
    (("personal", "profile", "contact"), "fa-id-card"),
    (("rag", "vector", "knowledge", "document"), "fa-database"),
    (("date", "time", "clock"), "fa-clock"),
    (("speech", "voice", "audio"), "fa-volume-high"),
    (("mail",), "fa-envelope"),
    (("code", "python"), "fa-code"),
    (("file",), "fa-file"),
]

app = FastAPI(title="NeuralDesk backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://darkzone17.github.io",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

_lock = threading.Lock()
_ns = None
_mtime = 0.0


# ---------------------------------------------------------------- notebook --
def load_notebook() -> dict:
    """Execute the notebook's code cells (re-runs automatically when it changes)."""
    global _ns, _mtime
    mtime = NOTEBOOK.stat().st_mtime
    if _ns is not None and mtime == _mtime:
        return _ns
    with _lock:
        if _ns is not None and mtime == _mtime:
            return _ns
        try:
            nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        except Exception as e:  # half-saved file: keep serving the last good version
            print(f"[notebook] cannot read yet: {e}")
            if _ns is not None:
                return _ns
            raise
        ns = {"__name__": "agents_notebook", "time": time}
        for i, cell in enumerate(nb.get("cells", [])):
            if cell.get("cell_type") != "code":
                continue
            src = "".join(cell.get("source", []))
            # skip the interactive terminal loop (input()) - the website replaces it
            if "input(" in src or "while True" in src:
                continue
            src = "\n".join(
                ln for ln in src.splitlines() if not ln.lstrip().startswith(("%", "!"))
            )
            try:
                exec(compile(src, f"<cell {i}>", "exec"), ns)
            except Exception as e:
                print(f"[notebook] cell {i} skipped: {type(e).__name__}: {e}")
        _ns, _mtime = ns, mtime
        print(f"[notebook] loaded {len(find_agents(ns))} agent(s)")
        return _ns


def find_agents(ns: dict) -> dict:
    return {
        k: v
        for k, v in ns.items()
        if not k.startswith("_") and type(v).__name__ == "CompiledStateGraph"
    }


def tools_of(graph, ns: dict) -> list:
    try:  # the tools the agent was really built with
        return list(graph.nodes["tools"].bound.tools_by_name.values())
    except Exception:
        return [t for t in ns.get("tool_kits", []) if hasattr(t, "name")]


def pretty(name: str) -> str:
    name = re.sub(r"^tool_", "", name)
    words = name.replace("_", " ").split()
    return " ".join(w if w.isupper() else w.capitalize() for w in words)


def icon_for(text: str) -> str:
    text = text.lower()
    for keys, icon in ICON_RULES:
        if any(k in text for k in keys):
            return icon
    return "fa-wrench"


def greeting_from(ns: dict) -> str:
    fn = ns.get("tool_greeting_tool")
    if fn is None:
        return ""
    try:
        return fn.invoke("") if hasattr(fn, "invoke") else fn("")
    except Exception:
        return ""


def describe_agents() -> list:
    ns = load_notebook()
    model = str(getattr(ns.get("llm"), "model", "") or "").replace("models/", "")
    meta_all = ns.get("AGENT_META", {}) if isinstance(ns.get("AGENT_META"), dict) else {}
    greeting = greeting_from(ns)
    out = []
    for idx, (key, graph) in enumerate(find_agents(ns).items()):
        meta = meta_all.get(key, {})
        tools = tools_of(graph, ns)
        tool_list = [
            {
                "n": pretty(t.name),
                "i": icon_for(t.name + " " + (t.description or "")),
                "d": (t.description or "").strip(),
            }
            for t in tools
        ]
        out.append(
            {
                "id": key,
                "name": meta.get("name") or pretty(key),
                "icon": meta.get("icon", "fa-robot"),
                "c": meta.get("color", PALETTE[idx % len(PALETTE)]),
                "tag": model or "agent",
                "model": model or "unknown model",
                "greeting": meta.get("greeting") or greeting,
                "desc": meta.get("desc")
                or f"AI agent with {len(tool_list)} tool{'s' if len(tool_list) != 1 else ''}: "
                + ", ".join(t["n"] for t in tool_list)
                + ".",
                "tools": tool_list,
                "tips": meta.get("tips", []),
            }
        )
    return out


# --------------------------------------------------------------------- API --
class Msg(BaseModel):
    role: str
    content: str


class AgentRequest(BaseModel):
    agent: str
    message: str
    history: List[Msg] = []


def text_of(message) -> str:
    c = message.content
    if isinstance(c, str):
        return c
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)


@app.get("/api/agents")
def api_agents():
    try:
        return {"agents": describe_agents()}
    except Exception as e:
        raise HTTPException(500, f"Could not read notebook: {e}")


@app.post("/api/agent")
def api_agent(req: AgentRequest):
    graph = find_agents(load_notebook()).get(req.agent)
    if graph is None:
        raise HTTPException(404, f"Agent '{req.agent}' not found in the notebook")
    messages = [(m.role, m.content) for m in req.history[-20:]] + [("user", req.message)]
    for attempt in range(3):  # same 429 retry idea as the notebook
        try:
            result = graph.invoke({"messages": messages})
            return {"reply": text_of(result["messages"][-1])}
        except Exception as e:
            if "429" in str(e) and attempt < 2:
                time.sleep(10 ** (attempt + 1))
                continue
            raise HTTPException(500, str(e))


@app.get("/")
def index():
    return FileResponse(HERE.parent / "index.html")
