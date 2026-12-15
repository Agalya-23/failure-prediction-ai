from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, Body, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from . import models, schemas
from .database import Base, engine, get_db
from .llm import (
    analyse_market,
    generate_swot,
    generate_feasibility,
    estimate_risk_inputs,
    generate_recommendations,
    generate_mitigation_suggestions,
)
from .services.risk_engine import calculate_risk
from .services.serialization import to_json_safe
from .services.langchain_agents import run_all_agents, chat_with_agent
from .services.early_warning import evaluate_early_warning
from .services.what_if_service import simulate_what_if

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Failure Prediction AI")

TAG_M2 = "Risk, SWOT & Feasibility"


# --- Default Endpoints ---
@app.get("/", tags=["default"])
def root():
    return {"message": "Failure Prediction AI Backend is running"}


@app.get("/health", tags=["default"])
def health():
    return {"status": "ok"}


# --- Project Core Endpoints ---
@app.post("/api/projects", response_model=schemas.ProjectOut, status_code=201, tags=["Projects"])
@app.post("/projects", response_model=schemas.ProjectOut, status_code=201, include_in_schema=False)
def create_project(data: schemas.ProjectCreate, db: Session = Depends(get_db)):
    project = models.Project(**data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@app.get("/api/projects", response_model=list[schemas.ProjectOut], tags=["Projects"])
@app.get("/projects", response_model=list[schemas.ProjectOut], include_in_schema=False)
def list_projects(db: Session = Depends(get_db)):
    return db.query(models.Project).order_by(
        models.Project.created_at.desc()
    ).all()


@app.get("/api/projects/{project_id}", response_model=schemas.ProjectOut, tags=["Projects"])
@app.get("/projects/{project_id}", response_model=schemas.ProjectOut, include_in_schema=False)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


# --- Milestone 1: Market Intelligence ---
@app.post("/api/projects/{project_id}/analyze", response_model=schemas.ProjectOut, tags=["Projects"])
@app.post("/projects/{project_id}/analyze", response_model=schemas.ProjectOut, include_in_schema=False)
def analyze_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    try:
        result = analyse_market(project)
    except Exception as e:
        raise HTTPException(502, f"AI analysis failed: {e}")

    project.market_analysis = models.MarketAnalysis(**result["market"])
    project.competitors = [
        models.CompetitorAnalysis(**c)
        for c in result["competitors"]
    ]

    db.commit()
    db.refresh(project)
    return project


# ==============================================================================
# MILESTONE 2: Risk, SWOT & Feasibility Endpoints
# ==============================================================================

# 1. Risk Assessment Endpoints
@app.post(
    "/api/projects/{project_id}/risk-assessment",
    response_model=schemas.RiskAssessmentOut,
    summary="Create Risk Assessment",
    tags=[TAG_M2]
)
@app.post("/projects/{project_id}/risk-assessment", response_model=schemas.RiskAssessmentOut, include_in_schema=False)
def create_risk_assessment(
    project_id: int,
    risk_input: schemas.RiskInput | None = Body(default=None),
    db: Session = Depends(get_db)
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    if risk_input is None:
        estimated_data = estimate_risk_inputs(project)
        risk_input = schemas.RiskInput(**estimated_data)

    calc = calculate_risk(risk_input)

    risk_obj = models.RiskAssessment(
        project_id=project.project_id,
        financial_risk=calc["financial_risk"],
        market_risk=calc["market_risk"],
        technical_risk=calc["technical_risk"],
        operational_risk=calc["operational_risk"],
        competition_regulatory_risk=calc["competition_regulatory_risk"],
        overall_risk_score=calc["overall_risk_score"],
        risk_level=calc["risk_level"],
        success_probability_indicator=calc["success_probability_indicator"],
        input_data=calc["input_data"],
    )

    project.risk_assessment = risk_obj
    db.commit()
    db.refresh(project)
    return project.risk_assessment


@app.get(
    "/api/projects/{project_id}/risk-assessment",
    response_model=schemas.RiskAssessmentOut,
    summary="Get Latest Risk Assessment",
    tags=[TAG_M2]
)
@app.get("/projects/{project_id}/risk-assessment", response_model=schemas.RiskAssessmentOut, include_in_schema=False)
def get_risk_assessment(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if not project.risk_assessment:
        raise HTTPException(404, "Risk assessment not yet created for this project")
    return project.risk_assessment


# 2. SWOT Endpoints
@app.post(
    "/api/projects/{project_id}/swot",
    response_model=schemas.SWOTOut,
    summary="Create Swot",
    tags=[TAG_M2]
)
@app.post("/projects/{project_id}/swot", response_model=schemas.SWOTOut, include_in_schema=False)
def create_swot(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    try:
        result = generate_swot(project)
    except Exception as e:
        raise HTTPException(502, f"AI SWOT generation failed: {e}")

    swot_obj = models.SWOTAnalysis(
        project_id=project.project_id,
        strengths=result["strengths"],
        weaknesses=result["weaknesses"],
        opportunities=result["opportunities"],
        threats=result["threats"],
        summary=result.get("summary"),
    )

    project.swot_analysis = swot_obj
    db.commit()
    db.refresh(project)
    return project.swot_analysis


@app.get(
    "/api/projects/{project_id}/swot",
    response_model=schemas.SWOTOut,
    summary="Get Latest Swot",
    tags=[TAG_M2]
)
@app.get("/projects/{project_id}/swot", response_model=schemas.SWOTOut, include_in_schema=False)
def get_swot(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if not project.swot_analysis:
        raise HTTPException(404, "SWOT analysis not yet created for this project")
    return project.swot_analysis


# 3. Feasibility Endpoints
@app.post(
    "/api/projects/{project_id}/feasibility",
    response_model=schemas.FeasibilityOut,
    summary="Create Feasibility",
    tags=[TAG_M2]
)
@app.post("/projects/{project_id}/feasibility", response_model=schemas.FeasibilityOut, include_in_schema=False)
def create_feasibility(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    try:
        result = generate_feasibility(project)
    except Exception as e:
        raise HTTPException(502, f"AI Feasibility assessment failed: {e}")

    feas_obj = models.FeasibilityAssessment(
        project_id=project.project_id,
        resources=result["resources"],
        timeline=result["timeline"],
        advantages=result["advantages"],
        proofs=result["proofs"],
        feasibility_score=result["feasibility_score"],
        feasibility_status=result["feasibility_status"],
    )

    project.feasibility_assessment = feas_obj
    db.commit()
    db.refresh(project)
    return project.feasibility_assessment


@app.get(
    "/api/projects/{project_id}/feasibility",
    response_model=schemas.FeasibilityOut,
    summary="Get Latest Feasibility",
    tags=[TAG_M2]
)
@app.get("/projects/{project_id}/feasibility", response_model=schemas.FeasibilityOut, include_in_schema=False)
def get_feasibility(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if not project.feasibility_assessment:
        raise HTTPException(404, "Feasibility assessment not yet created for this project")
    return project.feasibility_assessment
TAG_M3 = "Recommendations & Strategic Reasoning"

# ==========================================================
# MILESTONE 3: RECOMMENDATIONS & STRATEGIC REASONING
# ==========================================================


def _upsert_recommendation(db: Session, project_id: int, result: dict) -> models.StrategicRecommendation:
    safe_result = to_json_safe(result)
    existing = (
        db.query(models.StrategicRecommendation)
        .filter_by(project_id=project_id)
        .order_by(models.StrategicRecommendation.created_at.desc())
        .first()
    )
    if existing:
        existing.result = safe_result
        existing.created_at = datetime.utcnow()
        record = existing
    else:
        record = models.StrategicRecommendation(
            project_id=project_id,
            result=safe_result,
        )
        db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _upsert_mitigation(db: Session, project_id: int, result: dict) -> models.MitigationStrategy:
    safe_result = to_json_safe(result)
    existing = (
        db.query(models.MitigationStrategy)
        .filter_by(project_id=project_id)
        .order_by(models.MitigationStrategy.created_at.desc())
        .first()
    )
    if existing:
        existing.result = safe_result
        existing.created_at = datetime.utcnow()
        record = existing
    else:
        record = models.MitigationStrategy(
            project_id=project_id,
            result=safe_result,
        )
        db.add(record)
    db.commit()
    db.refresh(record)
    return record


# 1. Generate Strategic Recommendations
@app.post(
    "/api/projects/{project_id}/recommendations",
    response_model=schemas.RecommendationOut,
    tags=[TAG_M3],
)
@app.post(
    "/projects/{project_id}/recommendations",
    response_model=schemas.RecommendationOut,
    include_in_schema=False,
)
def create_recommendations(
    project_id: int,
    force: bool = Query(default=False, description="Force regeneration even if recommendations already exist"),
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    if not force:
        existing = (
            db.query(models.StrategicRecommendation)
            .filter_by(project_id=project_id)
            .order_by(models.StrategicRecommendation.created_at.desc())
            .first()
        )
        if existing:
            return existing

    try:
        result = generate_recommendations(project)
    except ValueError as e:
        raise HTTPException(502, f"Invalid AI recommendation response: {e}")
    except Exception as e:
        raise HTTPException(502, f"Recommendation generation failed: {e}")

    try:
        return _upsert_recommendation(db, project_id, result)
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(500, f"Database error saving recommendations: {e}")


# Get Strategic Recommendations
@app.get(
    "/api/projects/{project_id}/recommendations",
    response_model=list[schemas.RecommendationOut],
    tags=[TAG_M3],
)
@app.get(
    "/projects/{project_id}/recommendations",
    response_model=list[schemas.RecommendationOut],
    include_in_schema=False,
)
def get_recommendations(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    return (
        db.query(models.StrategicRecommendation)
        .filter_by(project_id=project_id)
        .order_by(models.StrategicRecommendation.created_at.desc())
        .all()
    )


# 2. Generate Mitigation Strategies
@app.post(
    "/api/projects/{project_id}/mitigation",
    response_model=schemas.MitigationOut,
    tags=[TAG_M3],
)
@app.post(
    "/projects/{project_id}/mitigation",
    response_model=schemas.MitigationOut,
    include_in_schema=False,
)
def create_mitigation(
    project_id: int,
    force: bool = Query(default=False, description="Force regeneration even if mitigation strategies already exist"),
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    if not force:
        existing = (
            db.query(models.MitigationStrategy)
            .filter_by(project_id=project_id)
            .order_by(models.MitigationStrategy.created_at.desc())
            .first()
        )
        if existing:
            return existing

    try:
        result = generate_mitigation_suggestions(project)
    except ValueError as e:
        raise HTTPException(502, f"Invalid AI mitigation response: {e}")
    except Exception as e:
        raise HTTPException(502, f"Mitigation generation failed: {e}")

    try:
        return _upsert_mitigation(db, project_id, result)
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(500, f"Database error saving mitigation strategies: {e}")


# Get Mitigation Strategies
@app.get(
    "/api/projects/{project_id}/mitigation",
    response_model=list[schemas.MitigationOut],
    tags=[TAG_M3],
)
@app.get(
    "/projects/{project_id}/mitigation",
    response_model=list[schemas.MitigationOut],
    include_in_schema=False,
)
def get_mitigation(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    return (
        db.query(models.MitigationStrategy)
        .filter_by(project_id=project_id)
        .order_by(models.MitigationStrategy.created_at.desc())
        .all()
    )


# ==========================================================
# LANGCHAIN MULTI-AGENT (RESEARCH, MATH & CODE)
# ==========================================================

TAG_AGENTS = "LangChain Agents (Research, Math & Code)"


@app.post(
    "/api/projects/{project_id}/agent-analyze",
    response_model=schemas.AgentAnalysisOut,
    tags=[TAG_AGENTS],
)
@app.post(
    "/projects/{project_id}/agent-analyze",
    response_model=schemas.AgentAnalysisOut,
    include_in_schema=False,
)
def run_agent_analysis(
    project_id: int,
    payload: schemas.AgentAnalyzeInput = Body(default_factory=schemas.AgentAnalyzeInput),
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    try:
        result = run_all_agents(
            project=project,
            research_query=payload.research_query,
            math_input=payload.math_input,
            code_input=payload.code_input,
        )
    except Exception as e:
        raise HTTPException(502, f"LangChain agent analysis failed: {e}")

    try:
        record = models.AgentAnalysis(
            project_id=project_id,
            research_query=payload.research_query,
            math_input=payload.math_input,
            code_input=payload.code_input,
            result=to_json_safe(result),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(500, f"Database error saving agent analysis: {e}")


@app.get(
    "/api/projects/{project_id}/agent-analyze",
    response_model=list[schemas.AgentAnalysisOut],
    tags=[TAG_AGENTS],
)
@app.get(
    "/projects/{project_id}/agent-analyze",
    response_model=list[schemas.AgentAnalysisOut],
    include_in_schema=False,
)
def get_agent_analyses(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    return (
        db.query(models.AgentAnalysis)
        .filter_by(project_id=project_id)
        .order_by(models.AgentAnalysis.created_at.desc())
        .all()
    )


@app.post(
    "/api/projects/{project_id}/agent-chat",
    response_model=schemas.AgentChatOut,
    tags=[TAG_AGENTS],
)
@app.post(
    "/projects/{project_id}/agent-chat",
    response_model=schemas.AgentChatOut,
    include_in_schema=False,
)
def chat_agent_endpoint(
    project_id: int,
    payload: schemas.AgentChatInput,
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    try:
        return chat_with_agent(
            project=project,
            agent_type=payload.agent_type,
            message=payload.message,
            history=payload.history,
        )
    except Exception as e:
        raise HTTPException(502, f"LangChain agent chat failed: {e}")


# ==========================================================
# EARLY WARNING SYSTEM & WHAT-IF SIMULATOR
# ==========================================================

TAG_EWS = "Early Warning & What-If Simulator"


@app.get(
    "/api/projects/{project_id}/early-warning",
    response_model=schemas.EarlyWarningOut,
    tags=[TAG_EWS],
)
def get_early_warning(project_id: int, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return evaluate_early_warning(project)


@app.post(
    "/api/projects/{project_id}/what-if",
    response_model=schemas.WhatIfOut,
    tags=[TAG_EWS],
)
def run_what_if_simulation(
    project_id: int,
    payload: schemas.WhatIfInput,
    db: Session = Depends(get_db),
):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return simulate_what_if(project, payload)
