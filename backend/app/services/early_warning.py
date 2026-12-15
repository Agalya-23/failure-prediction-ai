from app.services.ml_prediction_service import predict_project_risk


def classify_failure_level(score: float) -> str:
    """Classify project into Sir's 5 tiers: Critical, High, Moderate, Low Risk, Safe."""
    if score >= 75:
        return "Critical"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Moderate"
    if score >= 20:
        return "Low Risk"
    return "Safe"


def evaluate_early_warning(project) -> dict:
    """Evaluate possibility of project failure using Risk, Feasibility, SWOT, and Project details."""
    risk = getattr(project, "risk_assessment", None)
    feas = getattr(project, "feasibility_assessment", None)
    swot = getattr(project, "swot_analysis", None)
    mkt = getattr(project, "market_analysis", None)
    comps = getattr(project, "competitors", None) or []

    # Compute combined failure possibility score (0-100)
    if risk and feas:
        risk_score = float(risk.overall_risk_score)
        feas_risk = 100.0 - float(feas.feasibility_score)
        failure_prob = round((risk_score * 0.65) + (feas_risk * 0.35), 2)
    elif risk:
        failure_prob = round(float(risk.overall_risk_score), 2)
    elif feas:
        failure_prob = round(100.0 - float(feas.feasibility_score), 2)
    else:
        # Fallback estimate from budget
        budget = float(project.budget)
        failure_prob = 68.0 if budget < 25000 else (50.0 if budget < 100000 else 35.0)

    classification = classify_failure_level(failure_prob)

    # Build exactly 4 concise, clear warning points explaining WHY
    warnings = []

    # 1. Financial / Budget Warning
    budget = float(project.budget)
    if risk:
        fin = float(risk.financial_risk)
        warnings.append({
            "title": "Financial & Budget Exposure",
            "severity": "Critical" if fin >= 75 else ("High" if fin >= 55 else "Moderate"),
            "reason": f"Financial risk is {fin:.0f}% with a budget of ${budget:,.0f} for {project.business_model} execution.",
        })
    else:
        warnings.append({
            "title": "Financial & Budget Exposure",
            "severity": "High" if budget < 25000 else "Moderate",
            "reason": f"Allocated budget is ${budget:,.0f}; run Risk Assessment to quantify exact financial runway risk.",
        })

    # 2. Market & Competition Warning
    if risk or comps:
        mkt_r = float(risk.market_risk) if risk else 50.0
        comp_names = ", ".join(c.competitor_name for c in comps[:3]) if comps else "established players"
        warnings.append({
            "title": "Market Validation & Competition",
            "severity": "Critical" if mkt_r >= 75 else ("High" if mkt_r >= 55 else "Moderate"),
            "reason": f"Market risk is {mkt_r:.0f}% against {len(comps)} competitors ({comp_names}) in {project.target_market}.",
        })
    else:
        warnings.append({
            "title": "Market Validation & Competition",
            "severity": "Moderate",
            "reason": f"Target market ({project.target_market}) needs stronger validation against existing {project.industry} competitors.",
        })

    # 3. Feasibility & Execution Warning
    if feas:
        f_score = float(feas.feasibility_score)
        warnings.append({
            "title": "Feasibility & Resource Readiness",
            "severity": "Critical" if f_score < 35 else ("High" if f_score < 55 else "Low Risk"),
            "reason": f"Feasibility score is {f_score:.1f}% ({feas.feasibility_status}).",
        })
    elif risk:
        tech_r = float(risk.technical_risk)
        warnings.append({
            "title": "Technical & Execution Readiness",
            "severity": "High" if tech_r >= 60 else "Moderate",
            "reason": f"Technical risk stands at {tech_r:.0f}% based on current readiness and operational resources.",
        })
    else:
        warnings.append({
            "title": "Feasibility & Execution Readiness",
            "severity": "Moderate",
            "reason": "Feasibility assessment is pending; timeline and resource sufficiency are not yet verified.",
        })

    # 4. SWOT Weakness / Threat Warning
    if swot and (swot.weaknesses or swot.threats):
        top_w = swot.weaknesses[0] if swot.weaknesses else "Internal capability gaps"
        top_t = swot.threats[0] if swot.threats else "External market pressure"
        warnings.append({
            "title": "Key Strategic Vulnerability (SWOT)",
            "severity": "High" if failure_prob >= 60 else "Moderate",
            "reason": f"Primary weakness: {top_w} | Key threat: {top_t}",
        })
    else:
        warnings.append({
            "title": "Strategic & Operational Risk",
            "severity": "Moderate",
            "reason": f"Project '{project.project_name}' requires SWOT validation to uncover hidden operational threats.",
        })

    summary = (
        f"'{project.project_name}' is classified as **{classification}** "
        f"with an estimated **{failure_prob:.1f}%** possibility of failure based on "
        f"risk metrics, feasibility, SWOT, and project profile."
    )

    ml_inputs = dict(risk.input_data) if (risk and isinstance(risk.input_data, dict)) else {
        "budget_adequacy": 2 if budget < 25000 else 3,
        "market_validation": 3,
        "technical_readiness": 3,
        "team_experience": 3,
        "resource_availability": 3,
        "competition_intensity": 4 if len(comps) >= 3 else 3,
        "regulatory_complexity": 2,
    }
    try:
        ml_pred = predict_project_risk(ml_inputs)
    except FileNotFoundError:
        ml_pred = {"warning_level": "Model not found", "confidence": 0.0}

    return {
        "project_id": project.project_id,
        "failure_probability": failure_prob,
        "classification": classification,
        "summary": summary,
        "warnings": warnings[:4],
        "ml_prediction": ml_pred,
    }
