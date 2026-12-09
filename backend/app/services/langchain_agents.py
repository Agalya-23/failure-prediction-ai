import ast
import math
import operator
import os
from pathlib import Path
from dotenv import load_dotenv
from ddgs import DDGS
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI


def _get_llm(model_name: str | None = None) -> ChatGoogleGenerativeAI:
    env_file = Path(__file__).resolve().parent.parent.parent / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file, override=True)
    else:
        load_dotenv(override=True)

    api_key = os.environ.get("GEMINI_API_KEY", "")
    chosen_model = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(
        model=chosen_model,
        google_api_key=api_key,
        temperature=0.2,
    )


def _extract_text(result: dict) -> str:
    messages = result.get("messages", [])
    if not messages:
        return ""
    last_msg = messages[-1]
    content = getattr(last_msg, "content", "")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("text"):
                parts.append(item["text"])
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts).strip()
    return str(content).strip()


def _extract_tools_used(result: dict) -> list[str]:
    tools = []
    for msg in result.get("messages", []):
        tool_calls = getattr(msg, "tool_calls", None)
        if tool_calls:
            for tc in tool_calls:
                name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                if name and name not in tools:
                    tools.append(name)
    return tools


# ==============================================================================
# LANGCHAIN TOOLS
# ==============================================================================

@tool
def web_search(query: str) -> str:
    """Search the web using DuckDuckGo for real-time market trends, competitors, and industry insights."""
    try:
        results = list(DDGS().text(query, max_results=5))
        if not results:
            return "No online results found for this query."
        formatted = []
        for i, r in enumerate(results, 1):
            title = r.get("title", "No title")
            body = r.get("body", "")
            href = r.get("href", "")
            formatted.append(f"{i}. {title}\n   {body}\n   Source: {href}")
        return "\n\n".join(formatted)
    except Exception as e:
        return f"Web search error: {e}"


_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "round": round,
    "min": min,
    "max": max,
    "abs": abs,
    "sqrt": math.sqrt,
    "pow": pow,
}


def _eval_ast(node):
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        args = [_eval_ast(a) for a in node.args]
        return _SAFE_FUNCS[node.func.id](*args)
    raise ValueError(f"Unsupported expression element: {ast.dump(node)}")


@tool
def calculate_expression(expression: str) -> str:
    """Safely evaluate a mathematical expression (e.g., '50000 / 4000' or 'round(10000 * 0.15, 2)')."""
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        value = _eval_ast(tree)
        return f"{expression.strip()} = {value}"
    except Exception as e:
        return f"Calculation error for '{expression}': {e}"


@tool
def analyze_python_syntax(code: str) -> str:
    """Analyze Python code structure, syntax validity, function/class counts, and common anti-patterns."""
    findings = []
    try:
        tree = ast.parse(code)
        funcs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        imports = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports.extend(alias.name for alias in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module:
                imports.append(n.module)

        findings.append("Syntax: Valid Python syntax.")
        findings.append(f"Lines: {len(code.splitlines())} | Classes: {len(classes)} ({', '.join(classes) or 'none'}) | Functions: {len(funcs)} ({', '.join(funcs) or 'none'})")
        if imports:
            findings.append(f"Imports: {', '.join(sorted(set(imports)))}")

        # Basic static checks
        for n in ast.walk(tree):
            if isinstance(n, ast.ExceptHandler) and n.type is None:
                findings.append("Warning: Bare 'except:' clause detected; catch specific exceptions instead.")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"}:
                findings.append(f"Security Warning: Unsafe '{n.func.id}()' call detected.")
    except SyntaxError as e:
        findings.append(f"SyntaxError at line {e.lineno}: {e.msg}")

    return "\n".join(findings)


# ==============================================================================
# PROJECT CONTEXT BUILDER
# ==============================================================================

def _build_project_context(project) -> str:
    lines = [
        f"Project Name: {project.project_name}",
        f"Project Type: {project.project_type}",
        f"Industry: {project.industry}",
        f"Business Model: {project.business_model}",
        f"Budget: ${float(project.budget):,.2f}",
        f"Target Market: {project.target_market}",
        f"Description: {project.description}",
    ]

    if getattr(project, "market_analysis", None):
        m = project.market_analysis
        lines.append(
            f"\nExisting Market Analysis -> TAM: {m.tam}, SAM: {m.sam}, SOM: {m.som}, "
            f"Growth Rate: {m.growth_rate}. Summary: {m.summary}"
        )

    if getattr(project, "competitors", None):
        comp_names = ", ".join(c.competitor_name for c in project.competitors[:5])
        if comp_names:
            lines.append(f"Known Competitors: {comp_names}")

    if getattr(project, "risk_assessment", None):
        r = project.risk_assessment
        lines.append(
            f"\nExisting Risk Assessment -> Overall Risk: {float(r.overall_risk_score):.2f} ({r.risk_level}), "
            f"Success Probability: {float(r.success_probability_indicator):.2f}%, "
            f"Financial Risk: {float(r.financial_risk):.1f}%, Market Risk: {float(r.market_risk):.1f}%, "
            f"Technical Risk: {float(r.technical_risk):.1f}%, Operational Risk: {float(r.operational_risk):.1f}%"
        )

    return "\n".join(lines)


def _invoke_with_fallback(tools: list, system_prompt: str, user_prompt: str) -> dict:
    primary = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    models_to_try = [primary]
    for fb in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        if fb not in models_to_try:
            models_to_try.append(fb)

    last_err = None
    for model_name in models_to_try:
        try:
            llm = _get_llm(model_name)
            agent = create_agent(llm, tools=tools, system_prompt=system_prompt)
            result = agent.invoke({"messages": [{"role": "user", "content": user_prompt}]})
            text = _extract_text(result)
            if text:
                return {
                    "output": text,
                    "tools_used": _extract_tools_used(result),
                    "model": model_name,
                }
        except Exception as e:
            last_err = e
            continue

    raise last_err or RuntimeError("LangChain agent failed to produce a response.")


# ==============================================================================
# 3 SPECIALIZED AGENTS
# ==============================================================================

def run_research_agent(project, research_query: str | None = None) -> dict:
    context = _build_project_context(project)
    query_text = (research_query or "").strip() or (
        f"Latest market trends, key competitors, and challenges for {project.industry} "
        f"{project.business_model} targeting {project.target_market}"
    )

    system_prompt = (
        "You are the Research Agent for Failure Prediction AI. "
        "Always use the web_search tool at least once to gather real, up-to-date online information "
        "relevant to the startup project and its existing market/risk profile. "
        "Summarize the useful findings clearly in bullet points with source links where available."
    )
    user_prompt = (
        f"Project Context:\n{context}\n\n"
        f"Research Focus:\n{query_text}\n\n"
        "Search online and provide useful, actionable findings tailored to this project."
    )
    return _invoke_with_fallback([web_search], system_prompt, user_prompt)


def run_math_agent(project, math_input: str | None = None) -> dict:
    context = _build_project_context(project)
    calc_prompt = (math_input or "").strip() or (
        f"Using the project budget of ${float(project.budget):,.2f} and its risk level, "
        "calculate: (1) monthly burn rate for a 12-month runway, "
        "(2) recommended 20% contingency reserve, and "
        "(3) remaining net operational budget."
    )

    system_prompt = (
        "You are the Math Agent for Failure Prediction AI. "
        "Always use the calculate_expression tool to compute every numerical calculation accurately. "
        "Use the project's budget, market, and risk context to explain what the numbers mean for project viability."
    )
    user_prompt = (
        f"Project Context:\n{context}\n\n"
        f"Calculations Requested:\n{calc_prompt}\n\n"
        "Perform the calculations using calculate_expression and present the results clearly step by step."
    )
    return _invoke_with_fallback([calculate_expression], system_prompt, user_prompt)


def run_code_agent(project, code_input: str | None = None) -> dict:
    context = _build_project_context(project)
    has_code = bool((code_input or "").strip())

    system_prompt = (
        "You are the Code Agent for Failure Prediction AI. "
        "If Python code is provided, always run the analyze_python_syntax tool on it first, "
        "then provide clear, practical suggestions to improve reliability, security, performance, and alignment with the project's scale and risks. "
        "If no code is provided, recommend a clean technical architecture and starter code snippet tailored to the project."
    )

    if has_code:
        user_prompt = (
            f"Project Context:\n{context}\n\n"
            f"Code Submitted for Review:\n```\n{code_input.strip()}\n```\n\n"
            "Analyze the code and provide specific improvement suggestions and an improved version if helpful."
        )
    else:
        user_prompt = (
            f"Project Context:\n{context}\n\n"
            "No custom code was pasted. Recommend the best tech stack, key implementation guardrails "
            "based on the project's budget/risk, and a clean starter code pattern."
        )

    return _invoke_with_fallback([analyze_python_syntax], system_prompt, user_prompt)


def run_all_agents(
    project,
    research_query: str | None = None,
    math_input: str | None = None,
    code_input: str | None = None,
) -> dict:
    research_res = run_research_agent(project, research_query)
    math_res = run_math_agent(project, math_input)
    code_res = run_code_agent(project, code_input)

    return {
        "research": research_res,
        "math": math_res,
        "code": code_res,
    }


def chat_with_agent(
    project,
    agent_type: str,
    message: str,
    history: list[dict] | None = None,
) -> dict:
    context = _build_project_context(project)

    # Format recent chat history (last 8 turns) for multi-turn awareness
    history_lines = []
    for turn in (history or [])[-8:]:
        role = turn.get("role", "user")
        content = str(turn.get("content", "")).strip()
        if content:
            label = "User" if role == "user" else "Agent"
            history_lines.append(f"{label}: {content}")
    history_block = "\n".join(history_lines)

    if agent_type == "research":
        tools = [web_search]
        system_prompt = (
            "You are the Research Agent for Failure Prediction AI in an interactive chat. "
            "Use the web_search tool whenever the user asks for market data, competitors, trends, "
            "news, or online facts. Tailor every answer to the selected startup project's context."
        )
    elif agent_type == "math":
        tools = [calculate_expression]
        system_prompt = (
            "You are the Math Agent for Failure Prediction AI in an interactive chat. "
            "Use the calculate_expression tool for any numerical, financial, runway, burn rate, "
            "break-even, or risk calculations. Show clear step-by-step numbers."
        )
    else:
        tools = [analyze_python_syntax]
        system_prompt = (
            "You are the Code Agent for Failure Prediction AI in an interactive chat. "
            "If the user shares Python code, run analyze_python_syntax on it first, then give clear "
            "suggestions, bug fixes, and improved code. Otherwise help with technical architecture and code."
        )

    user_prompt = f"Selected Project Context:\n{context}\n\n"
    if history_block:
        user_prompt += f"Recent Conversation:\n{history_block}\n\n"
    user_prompt += f"User Message:\n{message}"

    res = _invoke_with_fallback(tools, system_prompt, user_prompt)
    return {
        "agent_type": agent_type,
        "reply": res["output"],
        "tools_used": res.get("tools_used", []),
        "model": res.get("model", ""),
    }
