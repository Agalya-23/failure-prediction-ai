from app.schemas import RiskInput, WhatIfInput
from app.services.risk_engine import calculate_risk
from app.services.ml_prediction_service import predict_project_risk


def _classify_5_tier(score: float) -> str:
    if score >= 75:
        return "Critical"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Moderate"
    if score >= 20:
        return "Low Risk"
    return "Safe"


def simulate_scenario(original_data: dict, changes: dict) -> dict:
    """Sir's What-If comparison engine: compares original vs simulated risk and runs ML prediction."""
    original_input = RiskInput(**original_data)
    simulated_data = original_input.model_dump()

    for key, value in changes.items():
        if value is not None and key in simulated_data:
            simulated_data[key] = int(value)

    simulated_inputs = RiskInput(**simulated_data)

    simulated_result = calculate_risk(simulated_inputs)
    original_result = calculate_risk(original_input)

    original_score = float(original_result["overall_risk_score"])
    simulated_score = float(simulated_result["overall_risk_score"])
    difference = round(simulated_score - original_score, 2)

    if difference < 0:
        status = "Improved"
        message = "Project risk has decreased"
    elif difference > 0:
        status = "Increased"
        message = "Project risk has increased"
    else:
        status = "Unchanged"
        message = "Project risk has remained unchanged"

    try:
        ml_result = predict_project_risk(simulated_inputs)
    except FileNotFoundError:
        ml_result = {"warning_level": "Model not found", "confidence": 0.0}

    return {
        "original": {
            "inputs": original_input.model_dump(),
            "risk_score": original_score,
            "risk_level": original_result["risk_level"],
        },
        "simulated": {
            "inputs": simulated_inputs.model_dump(),
            "risk_score": simulated_score,
            "risk_level": simulated_result["risk_level"],
            "sub_risks": {
                "financial_risk": simulated_result["financial_risk"],
                "market_risk": simulated_result["market_risk"],
                "technical_risk": simulated_result["technical_risk"],
                "operational_risk": simulated_result["operational_risk"],
                "competition_regulatory_risk": simulated_result["competition_regulatory_risk"],
            },
            "success_probability_indicator": simulated_result["success_probability_indicator"],
        },
        "comparison": {
            "score_difference": difference,
            "status": status,
            "message": message,
        },
        "ml_prediction": ml_result,
    }


def simulate_what_if(project, payload: WhatIfInput) -> dict:
    """Project-aware What-If simulation combining simulate_scenario() with step-by-step impact."""
    risk = getattr(project, "risk_assessment", None)
    base_inputs = dict(risk.input_data) if (risk and isinstance(risk.input_data, dict)) else {
        "budget_adequacy": 2,
        "market_validation": 2,
        "technical_readiness": 3,
        "team_experience": 2,
        "resource_availability": 3,
        "competition_intensity": 4,
        "regulatory_complexity": 2,
    }

    changes = {
        "budget_adequacy": payload.budget_adequacy,
        "team_experience": payload.team_experience,
        "market_validation": payload.market_validation,
        "competition_intensity": payload.competition_intensity,
        "technical_readiness": payload.technical_readiness,
        "resource_availability": payload.resource_availability,
        "regulatory_complexity": payload.regulatory_complexity,
    }

    scenario = simulate_scenario(base_inputs, changes)
    baseline_score = scenario["original"]["risk_score"]
    modified_score = scenario["simulated"]["risk_score"]
    baseline_level = _classify_5_tier(baseline_score)
    modified_level = _classify_5_tier(modified_score)

    # Progressive step-by-step breakdown
    steps = [
        {
            "step": "Current Project Baseline",
            "score": round(baseline_score, 2),
            "level": baseline_level,
            "delta": 0.0,
        }
    ]

    working = dict(base_inputs)
    prev_score = baseline_score
    tracked_labels = [
        ("budget_adequacy", "Budget Adequacy"),
        ("team_experience", "Team Experience"),
        ("market_validation", "Market Validation"),
        ("competition_intensity", "Competition Intensity"),
        ("technical_readiness", "Technical Readiness"),
        ("resource_availability", "Resource Availability"),
        ("regulatory_complexity", "Regulatory Complexity"),
    ]

    for key, label in tracked_labels:
        new_val = changes.get(key)
        if new_val is not None and int(new_val) != int(working.get(key, 3)):
            old_val = int(working.get(key, 3))
            working[key] = int(new_val)
            step_calc = calculate_risk(RiskInput(**working))
            new_score = step_calc["overall_risk_score"]
            steps.append({
                "step": f"{label} ({old_val} → {new_val})",
                "score": new_score,
                "level": _classify_5_tier(new_score),
                "delta": round(new_score - prev_score, 2),
            })
            prev_score = new_score

    return {
        "project_id": project.project_id,
        "baseline_score": round(baseline_score, 2),
        "baseline_level": baseline_level,
        "modified_score": modified_score,
        "modified_level": modified_level,
        "score_delta": scenario["comparison"]["score_difference"],
        "status": scenario["comparison"]["status"],
        "message": scenario["comparison"]["message"],
        "success_probability_before": round(100.0 - baseline_score, 2),
        "success_probability_after": scenario["simulated"]["success_probability_indicator"],
        "step_by_step_impact": steps,
        "sub_risks_after": scenario["simulated"]["sub_risks"],
        "modified_inputs": scenario["simulated"]["inputs"],
        "ml_prediction": scenario["ml_prediction"],
    }
