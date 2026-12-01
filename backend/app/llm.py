import os
import json
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from .services.serialization import to_json_safe, safe_json_dumps


# ============================================================
# ENVIRONMENT CONFIGURATION
# ============================================================

def _load_env():
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file, override=True)
    else:
        load_dotenv(override=True)


_load_env()


# ============================================================
# GEMINI CLIENT & MODEL CONFIGURATION
# ============================================================

def get_configured_model() -> str:
    _load_env()
    model = (os.getenv("GEMINI_MODEL") or "gemini-3.8-flash").strip()
    return model or "gemini-3.8-flash"


def get_client():
    _load_env()
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Check backend/.env")

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=30000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _get_models() -> list[str]:
    primary = get_configured_model()
    fallbacks = [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
    ]
    return [primary] + [m for m in fallbacks if m != primary]


# ============================================================
# JSON SERIALIZATION & EXTRACTION
# ============================================================

def _serialize(data: Any) -> str:
    return safe_json_dumps(data, indent=2)


def _extract_json(response_text: str) -> dict:
    if not response_text:
        raise ValueError("Gemini returned an empty response.")

    text = response_text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text).strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\})", text, re.DOTALL)
        if not match:
            raise ValueError("Could not parse Gemini response as valid JSON.")
        result = json.loads(match.group(1))

    if not isinstance(result, dict):
        raise ValueError("Expected top-level JSON object from Gemini.")

    return to_json_safe(result)


# ============================================================
# GEMINI API EXECUTION
# ============================================================

def _is_auth_error(error: Exception) -> bool:
    status_code = getattr(error, "code", None) or getattr(error, "status_code", None)
    if status_code in (401, 403):
        return True
    err_msg = str(error).lower()
    return any(
        phrase in err_msg
        for phrase in (
            "api_key_invalid",
            "api key not valid",
            "permission_denied",
            "unauthenticated",
        )
    ) or bool(re.search(r"\b(401|403)\b", err_msg))


def _execute_gemini_call(prompt: str, format_config: dict | None = None) -> dict:
    client = get_client()
    last_error = None

    for model in _get_models():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            return _extract_json(response.text)
        except Exception as error:
            last_error = error
            if _is_auth_error(error):
                raise RuntimeError(f"Gemini authentication failed: {error}") from error
            print(f"Gemini model {model} failed: {error}")

    raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")


# ============================================================
# PROJECT CONTEXT
# ============================================================

def _get_project_context(project) -> dict:
    return to_json_safe({
        "project_id": getattr(project, "project_id", None),
        "project_name": project.project_name,
        "project_type": project.project_type,
        "industry": project.industry,
        "business_model": project.business_model,
        "target_market": project.target_market,
        "budget": project.budget,
        "description": project.description,
    })


def collect_project_context(project) -> dict:
    """Safely collect project profile, market, competitors, risk, SWOT, and feasibility data."""
    market_data = None
    if getattr(project, "market_analysis", None):
        m = project.market_analysis
        market_data = {
            "tam": m.tam,
            "sam": m.sam,
            "som": m.som,
            "growth_rate": m.growth_rate,
            "summary": m.summary,
            "trends": m.trends,
            "opportunities": m.opportunities,
            "challenges": m.challenges,
        }

    competitors_data = []
    if getattr(project, "competitors", None):
        competitors_data = [
            {
                "competitor_name": c.competitor_name,
                "competitor_type": c.competitor_type,
                "market_position": c.market_position,
                "competitive_risk": c.competitive_risk,
            }
            for c in project.competitors
        ]

    risk_data = None
    if getattr(project, "risk_assessment", None):
        r = project.risk_assessment
        risk_data = {
            "financial_risk": r.financial_risk,
            "market_risk": r.market_risk,
            "technical_risk": r.technical_risk,
            "operational_risk": r.operational_risk,
            "competition_regulatory_risk": r.competition_regulatory_risk,
            "overall_risk_score": r.overall_risk_score,
            "risk_level": r.risk_level,
            "success_probability_indicator": r.success_probability_indicator,
            "input_data": r.input_data,
        }

    swot_data = None
    if getattr(project, "swot_analysis", None):
        s = project.swot_analysis
        swot_data = {
            "strengths": s.strengths,
            "weaknesses": s.weaknesses,
            "opportunities": s.opportunities,
            "threats": s.threats,
            "summary": s.summary,
        }

    feasibility_data = None
    if getattr(project, "feasibility_assessment", None):
        f = project.feasibility_assessment
        feasibility_data = {
            "resources": f.resources,
            "timeline": f.timeline,
            "advantages": f.advantages,
            "proofs": f.proofs,
            "feasibility_score": f.feasibility_score,
            "feasibility_status": f.feasibility_status,
        }

    return to_json_safe({
        "project": _get_project_context(project),
        "market_analysis": market_data,
        "competitors": competitors_data,
        "risk_assessment": risk_data,
        "swot_analysis": swot_data,
        "feasibility_assessment": feasibility_data,
    })


# ============================================================
# 1. MARKET ANALYSIS (MILESTONE 1)
# ============================================================

PROMPT = """You are a market research analyst. Analyse this project and respond with JSON only.

Project: {project_name} ({project_type})
Industry: {industry} | Business model: {business_model}
Target market: {target_market} | Budget: ${budget}
Description: {description}

Return exactly this JSON shape:
{{
  "market": {{
    "tam": "e.g. $2.4B",
    "sam": "e.g. $850M",
    "som": "e.g. $12M",
    "growth_rate": "e.g. 8.2% CAGR",
    "summary": "2-3 sentence market overview",
    "trends": [
      {{"year": 2022, "market_size_usd_bn": 1.8}}
    ],
    "opportunities": ["..."],
    "challenges": ["..."]
  }},
  "competitors": [
    {{
      "competitor_name": "...",
      "competitor_type": "direct or indirect",
      "market_position": "1-2 sentences",
      "competitive_risk": "Low, Medium or High"
    }}
  ]
}}

Give trends for 2022-2026 and 3-5 real, existing competitors.
All figures are estimates. Do not invent real-world facts."""


def analyse_market(project) -> dict:
    prompt = PROMPT.format(
        project_name=project.project_name,
        project_type=project.project_type,
        industry=project.industry,
        business_model=project.business_model,
        target_market=project.target_market,
        budget=to_json_safe(project.budget),
        description=project.description,
    )
    return _execute_gemini_call(prompt)


# ============================================================
# 2. SWOT ANALYSIS (MILESTONE 2)
# ============================================================

SWOT_PROMPT = """You are a senior strategic business consultant.
Perform a thorough, realistic SWOT Analysis for this project based on real market conditions and competitive landscape. Respond with JSON only.

Project: {project_name} ({project_type})
Industry: {industry} | Business model: {business_model}
Target market: {target_market} | Budget: ${budget}
Description: {description}
{market_context}

Return exactly this JSON structure:
{{
  "strengths": [
    "e.g. Unique technological algorithm providing 2x faster results",
    "e.g. Agile team with low burn rate"
  ],
  "weaknesses": [
    "e.g. Limited initial marketing budget compared to established players",
    "e.g. Lack of proven brand trust in enterprise segment"
  ],
  "opportunities": [
    "e.g. Rapidly growing demand in underserved regional markets",
    "e.g. Strategic partnership possibilities with existing vendors"
  ],
  "threats": [
    "e.g. Entrenched incumbents with significant price-slashing capability",
    "e.g. Shifting regulatory compliances"
  ],
  "summary": "A concise 2-sentence executive summary of the SWOT findings."
}}

Give 3 to 5 realistic, concrete bullet points for each quadrant."""


def generate_swot(project) -> dict:
    market_context = ""
    if getattr(project, "market_analysis", None):
        m = project.market_analysis
        market_context = f"\nMarket Summary: {m.summary} | Growth Rate: {m.growth_rate}"
        if getattr(project, "competitors", None):
            comps = ", ".join([c.competitor_name for c in project.competitors[:4]])
            market_context += f"\nKnown Competitors: {comps}"

    prompt = SWOT_PROMPT.format(
        project_name=project.project_name,
        project_type=project.project_type,
        industry=project.industry,
        business_model=project.business_model,
        target_market=project.target_market,
        budget=to_json_safe(project.budget),
        description=project.description,
        market_context=market_context,
    )
    return _execute_gemini_call(prompt)


# ============================================================
# 3. FEASIBILITY ASSESSMENT (MILESTONE 2)
# ============================================================

FEASIBILITY_PROMPT = """You are an expert technical and operational project feasibility auditor.
Assess the feasibility of this project covering Resources, Timeline, Advantages, Proofs, and Overall Feasibility. Respond with JSON only.

Project: {project_name} ({project_type})
Industry: {industry} | Business model: {business_model}
Target market: {target_market} | Budget: ${budget}
Description: {description}
{market_context}

Return exactly this JSON structure:
{{
  "resources": "Detail key human capital, cloud infrastructure, domain expertise, and tools needed vs budget adequacy.",
  "timeline": "Estimated realistic timeline to MVP and market launch (e.g. 3-6 months prototype, 6-12 months launch).",
  "advantages": "Core defensible competitive advantages and value propositions that make this feasible.",
  "proofs": "Market validations, proof of concept signals, consumer adoption indicators or comparable success cases.",
  "feasibility_score": 74.5,
  "feasibility_status": "High Feasibility with Strong Market Potential"
}}

Guidelines:
1. feasibility_score: Number between 0 and 100.
2. feasibility_status: Brief status like 'High Feasibility', 'Moderate Feasibility with Significant Improvements Needed', etc.
3. Be realistic based on budget and complexity."""


def generate_feasibility(project) -> dict:
    market_context = ""
    if getattr(project, "market_analysis", None):
        m = project.market_analysis
        market_context = f"\nMarket Summary: {m.summary} | Growth Rate: {m.growth_rate}"

    prompt = FEASIBILITY_PROMPT.format(
        project_name=project.project_name,
        project_type=project.project_type,
        industry=project.industry,
        business_model=project.business_model,
        target_market=project.target_market,
        budget=to_json_safe(project.budget),
        description=project.description,
        market_context=market_context,
    )
    return _execute_gemini_call(prompt)


# ============================================================
# 4. RISK ASSESSMENT INPUTS (MILESTONE 2)
# ============================================================

RISK_INPUTS_ESTIMATE_PROMPT = """You are an expert venture analyst evaluating startup risk parameters on a 1 to 5 scale (1 = lowest/worst, 5 = highest/best/most favorable).
Evaluate these 7 parameters for the given project:

Project: {project_name} ({project_type})
Industry: {industry} | Business model: {business_model}
Target market: {target_market} | Budget: ${budget}
Description: {description}

Return JSON with 7 integers between 1 and 5:
{{
  "budget_adequacy": 3,
  "market_validation": 3,
  "technical_readiness": 3,
  "team_experience": 3,
  "resource_availability": 3,
  "competition_intensity": 4,
  "regulatory_complexity": 2
}}"""


def estimate_risk_inputs(project) -> dict:
    prompt = RISK_INPUTS_ESTIMATE_PROMPT.format(
        project_name=project.project_name,
        project_type=project.project_type,
        industry=project.industry,
        business_model=project.business_model,
        target_market=project.target_market,
        budget=to_json_safe(project.budget),
        description=project.description,
    )
    keys = [
        "budget_adequacy",
        "market_validation",
        "technical_readiness",
        "team_experience",
        "resource_availability",
        "competition_intensity",
        "regulatory_complexity",
    ]
    try:
        res = _execute_gemini_call(prompt)
        return {k: max(1, min(5, int(res.get(k, 3)))) for k in keys}
    except Exception:
        return {
            "budget_adequacy": 3,
            "market_validation": 3,
            "technical_readiness": 3,
            "team_experience": 3,
            "resource_availability": 3,
            "competition_intensity": 3,
            "regulatory_complexity": 2,
        }


# ============================================================
# 5. STRATEGIC RECOMMENDATIONS
# ============================================================

RECOMMENDATION_PROMPT = """You are an expert business strategy consultant and startup advisor.

Analyse the project details and all available intelligence to provide customized, actionable strategic recommendations.

Project Details:
{project_details}

Market & Competitor Context:
{market_context}

Existing Risk Assessment:
{risk_context}

Existing SWOT Analysis:
{swot_context}

Existing Feasibility Assessment:
{feasibility_context}

Return JSON only in this exact structure:
{{
    "strategic_recommendations": [
        {{
            "title": "Concise, actionable recommendation title",
            "category": "Business Growth | Funding | Market Expansion | Competitive Advantage | Cost Optimization | Team & Operations",
            "description": "Detailed, project-specific strategic recommendation explaining exact steps",
            "reason": "Why it matters specifically for this project's risks, market, and budget",
            "priority": "Critical | High | Medium | Low",
            "timeline": "e.g. Immediate (0-3 months), Short-term (3-6 months), Medium-term (6-12 months)",
            "expected_impact": "Concrete, measurable expected business impact"
        }}
    ]
}}

Requirements:
1. Generate 6 comprehensive, project-specific recommendations — one covering each of these strategic pillars:
   - Business growth strategies (category: "Business Growth")
   - Funding recommendations (category: "Funding")
   - Market expansion strategies (category: "Market Expansion")
   - Competitive advantage suggestions (category: "Competitive Advantage")
   - Cost optimization strategies (category: "Cost Optimization")
   - Team and operational improvement suggestions (category: "Team & Operations")
2. priority MUST be one of: "Critical", "High", "Medium", "Low".
3. Reference the exact project name, industry, business model, budget amount, target market, and highest risk factors from the Risk Assessment (if present).
4. expected_impact MUST state measurable, realistic outcomes (e.g., target burn reduction %, runway extension months, CAC/conversion improvement, or revenue milestone) appropriate to the project budget.
5. Every recommendation must be distinct — no generic or repeated advice across pillars.
6. Every field (title, category, description, reason, priority, timeline, expected_impact) must be non-empty.
"""


# ============================================================
# 6. RISK MITIGATION ENGINE
# ============================================================

MITIGATION_PROMPT = """You are an expert enterprise risk management consultant.

Analyze the project details, market landscape, and available risk/SWOT/feasibility assessments to identify concrete business risks and generate actionable mitigation strategies and business improvements.

Project Details:
{project_details}

Market & Competitor Context:
{market_context}

Risk Assessment:
{risk_context}

SWOT Analysis:
{swot_context}

Feasibility Assessment:
{feasibility_context}

Return JSON only in this exact structure:
{{
    "mitigation_strategies": [
        {{
            "category": "Financial | Market | Technical | Operational | Competition | Regulatory",
            "risk": "Specific risk title",
            "severity": "Critical | High | Medium | Low",
            "priority": "Critical | High | Medium | Low",
            "impact": "Critical Impact | High Impact | Medium Impact | Low Impact",
            "explanation": "Clear 1-2 sentence explanation of why this risk threatens this specific project",
            "mitigation": "Concrete mitigation action to reduce or eliminate the risk",
            "improvement": "Strategic business improvement suggestion tied to this risk",
            "timeline": "Implementation timeline (e.g. Immediate (0-1 month), 1-3 months, 3-6 months)"
        }}
    ],
    "overall_improvements": [
        "Concrete overall business improvement suggestion 1",
        "Concrete overall business improvement suggestion 2",
        "Concrete overall business improvement suggestion 3",
        "Concrete overall business improvement suggestion 4"
    ]
}}

Requirements:
1. Identify at least 6 distinct, project-specific risks covering ALL 6 categories:
   - "Financial"
   - "Market"
   - "Technical"
   - "Operational"
   - "Competition"
   - "Regulatory"
2. severity and priority MUST each be one of: "Critical", "High", "Medium", "Low".
3. Reference the project's actual budget, industry, target market, competitors, and Risk Assessment scores (if available). Do not produce generic or repeated items.
4. Every field (category, risk, severity, priority, impact, explanation, mitigation, improvement, timeline) must be non-empty and customized to the project.
5. Provide 4 to 6 actionable overall_improvements with measurable targets.
"""


def _normalize_priority(val: str | None) -> str:
    allowed = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
    key = (val or "Medium").strip().lower()
    return allowed.get(key, "Medium")


def _normalize_category(val: str | None) -> str:
    mapping = {
        "financial": "Financial",
        "finance": "Financial",
        "market": "Market",
        "technical": "Technical",
        "technology": "Technical",
        "operational": "Operational",
        "operations": "Operational",
        "competition": "Competition",
        "competitive": "Competition",
        "regulatory": "Regulatory",
        "compliance": "Regulatory",
        "legal": "Regulatory",
    }
    key = (val or "").strip().lower()
    for k, v in mapping.items():
        if k in key:
            return v
    return "Operational"


def validate_recommendations_payload(data: dict) -> dict:
    items = data.get("strategic_recommendations") or data.get("recommendations")
    if not isinstance(items, list) or not items:
        raise ValueError("AI response missing non-empty 'strategic_recommendations' list.")

    normalized = []
    for idx, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Recommendation #{idx} is not an object.")
        title = str(item.get("title") or "").strip()
        description = str(item.get("description") or "").strip()
        reason = str(item.get("reason") or item.get("why_it_matters") or item.get("action") or "").strip()
        timeline = str(item.get("timeline") or "Short-term (3-6 months)").strip()
        expected_impact = str(item.get("expected_impact") or item.get("expected_benefit") or "").strip()
        category = str(item.get("category") or "Business Growth").strip()
        priority = _normalize_priority(item.get("priority"))

        if not all([title, description, reason, timeline, expected_impact]):
            raise ValueError(f"Recommendation #{idx} is missing required fields.")

        normalized.append({
            "title": title,
            "category": category,
            "description": description,
            "reason": reason,
            "priority": priority,
            "timeline": timeline,
            "expected_impact": expected_impact,
        })

    return to_json_safe({"strategic_recommendations": normalized})


def validate_mitigation_payload(data: dict) -> dict:
    strategies = data.get("mitigation_strategies")
    if not isinstance(strategies, list) or not strategies:
        raise ValueError("AI response missing non-empty 'mitigation_strategies' list.")

    normalized_strategies = []
    for idx, item in enumerate(strategies, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Mitigation strategy #{idx} is not an object.")
        risk_title = str(item.get("risk") or item.get("risk_title") or "").strip()
        explanation = str(item.get("explanation") or item.get("risk_explanation") or "").strip()
        mitigation = str(item.get("mitigation") or item.get("mitigation_strategy") or item.get("mitigation_action") or "").strip()
        improvement = str(item.get("improvement") or item.get("improvement_suggestion") or "").strip()
        timeline = str(item.get("timeline") or "Short-term (1-3 months)").strip()
        severity = _normalize_priority(item.get("severity"))
        priority = _normalize_priority(item.get("priority") or severity)
        impact = str(item.get("impact") or f"{severity} Impact").strip()
        category = _normalize_category(item.get("category") or item.get("risk_category") or risk_title)

        if not all([risk_title, explanation, mitigation, improvement, timeline]):
            raise ValueError(f"Mitigation strategy #{idx} is missing required fields.")

        normalized_strategies.append({
            "category": category,
            "risk": risk_title,
            "severity": severity,
            "priority": priority,
            "impact": impact,
            "explanation": explanation,
            "mitigation": mitigation,
            "improvement": improvement,
            "timeline": timeline,
        })

    overall = data.get("overall_improvements")
    if not isinstance(overall, list) or not overall:
        raise ValueError("AI response missing non-empty 'overall_improvements' list.")
    normalized_overall = [str(x).strip() for x in overall if str(x).strip()]
    if not normalized_overall:
        raise ValueError("'overall_improvements' contains no valid suggestions.")

    return to_json_safe({
        "mitigation_strategies": normalized_strategies,
        "overall_improvements": normalized_overall,
    })


def _build_fallback_recommendations(project_details: dict, risk_ctx: dict | None, error: Exception) -> dict:
    name = project_details.get("project_name") or "Project"
    industry = project_details.get("industry") or "Technology"
    model = project_details.get("business_model") or "SaaS"
    target = project_details.get("target_market") or "target customers"
    budget = float(project_details.get("budget") or 0)
    overall_score = float((risk_ctx or {}).get("overall_risk_score") or 50.0)
    fin_risk = float((risk_ctx or {}).get("financial_risk") or 50.0)
    mkt_risk = float((risk_ctx or {}).get("market_risk") or 50.0)

    return to_json_safe({
        "fallback_used": True,
        "warning": f"Gemini API unavailable ({error}); generated project-tailored baseline recommendations.",
        "strategic_recommendations": [
            {
                "title": f"Validate {name} Unit Economics in {target}",
                "category": "Business Growth",
                "description": f"Run a focused 60-day pilot for {name} ({model}) within a narrow segment of {target} before scaling customer acquisition across {industry}.",
                "reason": f"Market risk is currently {mkt_risk:.1f}% and overall risk score is {overall_score:.2f}%, so validating willingness-to-pay early protects capital.",
                "priority": "Critical" if mkt_risk >= 60 else "High",
                "timeline": "Immediate (0-2 months)",
                "expected_impact": "Achieve >=15% pilot-to-paid conversion and validate target CAC payback under 6 months.",
            },
            {
                "title": f"Stage ${budget:,.0f} Capital Allocation & Milestone Tranches",
                "category": "Funding",
                "description": f"Gate the ${budget:,.2f} budget for {name} behind validated MVP traction milestones and prepare angel/seed documentation for runway extension.",
                "reason": f"Financial risk stands at {fin_risk:.1f}%; disciplined tranche budgeting prevents premature burn before product-market fit.",
                "priority": "Critical" if fin_risk >= 60 else "High",
                "timeline": "Short-term (1-4 months)",
                "expected_impact": "Extend effective operating runway by 4-6 months and reduce capital waste by 20-30%.",
            },
            {
                "title": f"Phased {industry} Market Expansion Playbook",
                "category": "Market Expansion",
                "description": f"Establish dense early adoption in one beachhead segment of {target} before expanding {name}'s {model} offering to adjacent geographies or verticals.",
                "reason": "Concentrated market entry builds referral density and lowers distribution costs compared to broad launches.",
                "priority": "High",
                "timeline": "Short-term (3-6 months)",
                "expected_impact": "Increase organic/referral acquisition share to >=25% of new customers within 2 quarters.",
            },
            {
                "title": f"Build Defensible Differentiation for {name}",
                "category": "Competitive Advantage",
                "description": f"Double down on {name}'s core workflow advantage and proprietary data/integrations tailored to {industry} buyers in {target}.",
                "reason": "Incumbents compete aggressively on price; vertical workflow lock-in improves retention and pricing power.",
                "priority": "High",
                "timeline": "Medium-term (3-9 months)",
                "expected_impact": "Lift 90-day customer retention above 80% and differentiate from generic horizontal alternatives.",
            },
            {
                "title": "Lean Infrastructure & Burn-Rate Optimization",
                "category": "Cost Optimization",
                "description": f"Keep fixed overhead low by using usage-based cloud tiers, automated onboarding, and modular third-party APIs aligned with {name}'s ${budget:,.0f} budget.",
                "reason": "Controlling fixed monthly burn preserves flexibility while iterating on early customer feedback.",
                "priority": "Medium",
                "timeline": "Immediate (0-3 months)",
                "expected_impact": "Reduce non-core infrastructure and operational spend by 15-25% during early rollout.",
            },
            {
                "title": "Cross-Functional Execution & Feedback Cadence",
                "category": "Team & Operations",
                "description": f"Institute bi-weekly customer discovery sprints and clear ownership metrics across product, engineering, and {industry} domain advisors.",
                "reason": "Tight feedback loops shorten iteration cycles and directly lower operational execution risk.",
                "priority": "Medium",
                "timeline": "Short-term (1-3 months)",
                "expected_impact": "Cut feature-to-feedback cycle time by 35% and improve milestone delivery predictability.",
            },
        ],
    })


def _build_fallback_mitigation(project_details: dict, risk_ctx: dict | None, error: Exception) -> dict:
    name = project_details.get("project_name") or "Project"
    industry = project_details.get("industry") or "Technology"
    model = project_details.get("business_model") or "SaaS"
    target = project_details.get("target_market") or "target market"
    budget = float(project_details.get("budget") or 0)

    def _sev(score_val: float | None, default: str = "Medium") -> str:
        if score_val is None:
            return default
        if score_val >= 75:
            return "Critical"
        if score_val >= 60:
            return "High"
        if score_val >= 35:
            return "Medium"
        return "Low"

    fin_sev = _sev((risk_ctx or {}).get("financial_risk"), "High")
    mkt_sev = _sev((risk_ctx or {}).get("market_risk"), "High")
    tech_sev = _sev((risk_ctx or {}).get("technical_risk"), "Medium")
    ops_sev = _sev((risk_ctx or {}).get("operational_risk"), "Medium")
    comp_sev = _sev((risk_ctx or {}).get("competition_regulatory_risk"), "Medium")

    return to_json_safe({
        "fallback_used": True,
        "warning": f"Gemini API unavailable ({error}); generated project-tailored baseline risk mitigations.",
        "mitigation_strategies": [
            {
                "category": "Financial",
                "risk": f"Runway Exhaustion on ${budget:,.0f} Budget",
                "severity": fin_sev,
                "priority": fin_sev,
                "impact": f"{fin_sev} Impact",
                "explanation": f"{name} faces burn-rate pressure if customer acquisition or development overruns the ${budget:,.2f} budget.",
                "mitigation": "Enforce monthly burn caps, milestone-gated spending, and a 20% contingency reserve.",
                "improvement": f"Introduce upfront annual/quarterly {model} pricing tiers to accelerate cash collection.",
                "timeline": "Immediate (0-1 month)",
            },
            {
                "category": "Market",
                "risk": f"Slow Adoption in {target}",
                "severity": mkt_sev,
                "priority": mkt_sev,
                "impact": f"{mkt_sev} Impact",
                "explanation": f"Early assumptions about buyer urgency in {target} may not convert immediately into paid {model} revenue.",
                "mitigation": "Validate demand with 15-20 structured customer interviews and pre-launch LOIs or paid pilots.",
                "improvement": "Refine onboarding around the single highest-urgency pain point before broad marketing.",
                "timeline": "1-2 months",
            },
            {
                "category": "Technical",
                "risk": f"Delivery & Reliability Bottlenecks in {name}",
                "severity": tech_sev,
                "priority": tech_sev,
                "impact": f"{tech_sev} Impact",
                "explanation": f"Building and scaling {name} within {industry} requires reliable architecture without over-engineering.",
                "mitigation": "Ship a modular MVP with automated regression tests, error monitoring, and managed cloud services.",
                "improvement": "Adopt CI/CD and telemetry dashboards to detect latency or failure spikes early.",
                "timeline": "1-3 months",
            },
            {
                "category": "Operational",
                "risk": "Execution Bandwidth & Skill Gaps",
                "severity": ops_sev,
                "priority": ops_sev,
                "impact": f"{ops_sev} Impact",
                "explanation": f"Key-person dependencies or missing {industry} go-to-market skills can delay launch milestones.",
                "mitigation": "Document core processes, engage fractional domain advisors, and outsource non-core tasks.",
                "improvement": "Define weekly KPI scorecards covering delivery velocity, support response, and onboarding.",
                "timeline": "1-3 months",
            },
            {
                "category": "Competition",
                "risk": f"Incumbent Pushback in {industry}",
                "severity": comp_sev,
                "priority": comp_sev,
                "impact": f"{comp_sev} Impact",
                "explanation": f"Established {industry} players can match generic features or discount pricing against {name}.",
                "mitigation": f"Focus on underserved workflows in {target} and build high-switching-cost integrations.",
                "improvement": "Publish case studies and measurable ROI benchmarks from early pilot customers.",
                "timeline": "2-4 months",
            },
            {
                "category": "Regulatory",
                "risk": f"{industry} Compliance & Data Governance Exposure",
                "severity": comp_sev,
                "priority": "High" if comp_sev in ("Critical", "High") else "Medium",
                "impact": f"{comp_sev} Impact",
                "explanation": f"Operating {name} in {industry} requires adhering to applicable privacy, consumer, and sector regulations.",
                "mitigation": "Implement role-based access control, encryption at rest/transit, and a pre-launch compliance checklist.",
                "improvement": "Schedule quarterly legal/compliance reviews as product scope expands.",
                "timeline": "1-3 months",
            },
        ],
        "overall_improvements": [
            f"Align {name}'s ${budget:,.0f} budget with strict 90-day pilot KPIs before scaling paid acquisition.",
            f"Embed continuous customer feedback loops across {target} to sharpen product-market fit.",
            f"Establish standardized risk tracking across Financial, Market, Technical, Operational, Competition, and Regulatory areas.",
            "Maintain a rolling 6-month cash-flow forecast and contingency plan tied to conversion milestones.",
        ],
    })


def generate_recommendations(
    project,
    risk_assessment=None,
    swot_analysis=None,
    market_analysis=None,
    competitors=None,
    feasibility_assessment=None,
) -> dict:
    ctx = collect_project_context(project) if hasattr(project, "project_name") else project
    project_details = ctx.get("project", ctx)
    market_ctx = {
        "market_analysis": market_analysis if market_analysis is not None else ctx.get("market_analysis"),
        "competitors": competitors if competitors is not None else ctx.get("competitors", []),
    }
    risk_ctx = risk_assessment if risk_assessment is not None else ctx.get("risk_assessment")
    swot_ctx = swot_analysis if swot_analysis is not None else ctx.get("swot_analysis")
    feas_ctx = feasibility_assessment if feasibility_assessment is not None else ctx.get("feasibility_assessment")

    prompt = RECOMMENDATION_PROMPT.format(
        project_details=_serialize(project_details),
        market_context=_serialize(market_ctx or {}),
        risk_context=_serialize(risk_ctx or {"status": "Not yet generated"}),
        swot_context=_serialize(swot_ctx or {"status": "Not yet generated"}),
        feasibility_context=_serialize(feas_ctx or {"status": "Not yet generated"}),
    )

    try:
        raw = _execute_gemini_call(prompt)
        return validate_recommendations_payload(raw)
    except Exception as exc:
        if project_details and project_details.get("project_name"):
            return _build_fallback_recommendations(project_details, risk_ctx, exc)
        raise


def generate_mitigation_suggestions(
    project,
    risk_assessment=None,
    swot_analysis=None,
    market_analysis=None,
    competitors=None,
    feasibility_assessment=None,
) -> dict:
    ctx = collect_project_context(project) if hasattr(project, "project_name") else project
    project_details = ctx.get("project", ctx)
    market_ctx = {
        "market_analysis": market_analysis if market_analysis is not None else ctx.get("market_analysis"),
        "competitors": competitors if competitors is not None else ctx.get("competitors", []),
    }
    risk_ctx = risk_assessment if risk_assessment is not None else ctx.get("risk_assessment")
    swot_ctx = swot_analysis if swot_analysis is not None else ctx.get("swot_analysis")
    feas_ctx = feasibility_assessment if feasibility_assessment is not None else ctx.get("feasibility_assessment")

    prompt = MITIGATION_PROMPT.format(
        project_details=_serialize(project_details),
        market_context=_serialize(market_ctx or {}),
        risk_context=_serialize(risk_ctx or {"status": "Not yet generated"}),
        swot_context=_serialize(swot_ctx or {"status": "Not yet generated"}),
        feasibility_context=_serialize(feas_ctx or {"status": "Not yet generated"}),
    )

    try:
        raw = _execute_gemini_call(prompt)
        return validate_mitigation_payload(raw)
    except Exception as exc:
        if project_details and project_details.get("project_name"):
            return _build_fallback_mitigation(project_details, risk_ctx, exc)
        raise
