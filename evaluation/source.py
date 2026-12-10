"""Load production code with explicit dependencies and without app startup."""

import ast
import json
from pathlib import Path
from types import SimpleNamespace

from groq import APIError

from backend.agents import prompts
from backend.agents.scorecards import InterviewPlan, Scorecard

ROOT = Path(__file__).resolve().parents[1]


def source_namespace(path, bindings, select, *, remove_decorators=False):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if select(node)]
    if remove_decorators:
        for node in tree.body:
            node.decorator_list = []
    namespace = {"__name__": "evaluation.production", **bindings}
    exec(compile(tree, str(ROOT / path), "exec"), namespace)
    return namespace


def graph_namespace(client, *, compiled=False):
    path = "backend/agents/graph.py"
    bindings = {
        "groq_client": client, "json": json, "APIError": APIError,
        "Scorecard": Scorecard, "InterviewPlan": InterviewPlan,
        **{name: value for name, value in vars(prompts).items() if name.endswith("_PROMPT")},
    }
    if compiled:
        from langgraph.graph import END, StateGraph

        bindings.update(END=END, StateGraph=StateGraph)

    def select(node):
        if isinstance(node, ast.ImportFrom):
            return node.module == "typing"
        if isinstance(node, ast.Import):
            return all(alias.name in {"operator", "json"} for alias in node.names)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            return True
        if isinstance(node, ast.Assign):
            return compiled and any(
                isinstance(target, ast.Name) and target.id in {"workflow", "interview_graph"}
                for target in node.targets
            )
        return (compiled and isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Attribute)
                and isinstance(node.value.func.value, ast.Name)
                and node.value.func.value.id == "workflow")

    return source_namespace(path, bindings, select)


def completion(content):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
