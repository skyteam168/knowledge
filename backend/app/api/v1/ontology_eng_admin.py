"""Admin APIs for ontology engineering projects (QONT1–QONT3)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile

from app.api.deps import (
    AuthzCacheDep,
    DbSessionDep,
    RequestContextDep,
    ResourcesDep,
    require_permission,
)
from app.schemas.common import Page
from app.schemas.ontology_eng import (
    OntologyEngAiAdoptIn,
    OntologyEngAiCandidateOut,
    OntologyEngAiEvidenceOut,
    OntologyEngAiPipelineOut,
    OntologyEngAiTaskAttachDocumentIn,
    OntologyEngAiTaskCreate,
    OntologyEngAiTaskOut,
    OntologyEngAxiomCreate,
    OntologyEngAxiomOut,
    OntologyEngBusinessDatatypeCreate,
    OntologyEngBusinessDatatypeOut,
    OntologyEngDataRuleCreate,
    OntologyEngDataRuleEvaluateIn,
    OntologyEngDataRuleEvaluateOut,
    OntologyEngDataRuleOut,
    OntologyEngEnumCreate,
    OntologyEngEnumDetailOut,
    OntologyEngEnumItemCreate,
    OntologyEngEnumItemOut,
    OntologyEngEnumOut,
    OntologyEngGoalCreate,
    OntologyEngGoalDetailOut,
    OntologyEngGoalLinkRelationsIn,
    OntologyEngGoalLinkTypesIn,
    OntologyEngGoalOut,
    OntologyEngGoalUpdate,
    OntologyEngGoalVerificationCreate,
    OntologyEngQualityExportOut,
    OntologyEngQualityReportOut,
    OntologyEngRelationCreate,
    OntologyEngRelationDetailOut,
    OntologyEngRelationEdgeCreate,
    OntologyEngRelationEdgeOut,
    OntologyEngRelationLinkGoalsIn,
    OntologyEngRelationOut,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeAttrOut,
    OntologyEngTypeAttrValueIn,
    OntologyEngTypeCreate,
    OntologyEngTypeDetailOut,
    OntologyEngTypeLinkGoalsIn,
    OntologyEngTypeOut,
    OntologyEngTypeUpdate,
    OntologyProjectCreate,
    OntologyProjectOut,
    OntologyProjectUpdate,
    OntologyProjectVersionCreate,
    OntologyProjectVersionOut,
    OntologyProjectVersionUpdate,
)
from app.services.ontology_eng.service import OntologyEngService

router = APIRouter(
    prefix="/admin/ontology-eng",
    tags=["admin:ontology-eng"],
    dependencies=[Depends(require_permission("admin:retrieval"))],
)


def get_service(
    session: DbSessionDep,
    ctx: RequestContextDep,
    cache: AuthzCacheDep,
    resources: ResourcesDep,
) -> OntologyEngService:
    return OntologyEngService(
        session, ctx, cache, storage=resources.storage, llm=resources.llm
    )


ServiceDep = Annotated[OntologyEngService, Depends(get_service)]


@router.get("/projects", response_model=list[OntologyProjectOut])
async def list_projects(service: ServiceDep) -> list[OntologyProjectOut]:
    return await service.list_projects()


@router.post("/projects", response_model=OntologyProjectOut, status_code=201)
async def create_project(
    data: OntologyProjectCreate, service: ServiceDep
) -> OntologyProjectOut:
    return await service.create_project(data)


@router.get("/projects/{project_id}", response_model=OntologyProjectOut)
async def get_project(project_id: str, service: ServiceDep) -> OntologyProjectOut:
    return await service.get_project(project_id)


@router.patch("/projects/{project_id}", response_model=OntologyProjectOut)
async def update_project(
    project_id: str, data: OntologyProjectUpdate, service: ServiceDep
) -> OntologyProjectOut:
    return await service.update_project(project_id, data)


@router.delete("/projects/{project_id}", status_code=204, response_class=Response)
async def delete_project(project_id: str, service: ServiceDep) -> Response:
    await service.delete_project(project_id)
    return Response(status_code=204)


@router.get(
    "/projects/{project_id}/versions",
    response_model=list[OntologyProjectVersionOut],
)
async def list_versions(
    project_id: str, service: ServiceDep
) -> list[OntologyProjectVersionOut]:
    return await service.list_versions(project_id)


@router.post(
    "/projects/{project_id}/versions",
    response_model=OntologyProjectVersionOut,
    status_code=201,
)
async def create_version(
    project_id: str, data: OntologyProjectVersionCreate, service: ServiceDep
) -> OntologyProjectVersionOut:
    return await service.create_version(project_id, data)


@router.patch("/versions/{version_id}", response_model=OntologyProjectVersionOut)
async def update_version(
    version_id: str, data: OntologyProjectVersionUpdate, service: ServiceDep
) -> OntologyProjectVersionOut:
    return await service.update_version(version_id, data)


@router.post(
    "/versions/{version_id}/activate",
    response_model=OntologyProjectVersionOut,
)
async def activate_version(
    version_id: str, service: ServiceDep
) -> OntologyProjectVersionOut:
    return await service.activate_version(version_id)


@router.get(
    "/projects/{project_id}/versions/{version_id}/types",
    response_model=list[OntologyEngTypeOut],
)
async def list_types(
    project_id: str, version_id: str, service: ServiceDep
) -> list[OntologyEngTypeOut]:
    return await service.list_types(project_id, version_id)


@router.post(
    "/projects/{project_id}/versions/{version_id}/types",
    response_model=OntologyEngTypeOut,
    status_code=201,
)
async def create_type(
    project_id: str,
    version_id: str,
    data: OntologyEngTypeCreate,
    service: ServiceDep,
) -> OntologyEngTypeOut:
    return await service.create_type(project_id, version_id, data)


@router.get("/types/{type_id}", response_model=OntologyEngTypeDetailOut)
async def get_type(type_id: str, service: ServiceDep) -> OntologyEngTypeDetailOut:
    return await service.get_type_detail(type_id)


@router.patch("/types/{type_id}", response_model=OntologyEngTypeOut)
async def update_type(
    type_id: str, data: OntologyEngTypeUpdate, service: ServiceDep
) -> OntologyEngTypeOut:
    return await service.update_type(type_id, data)


@router.put("/types/{type_id}/goals", response_model=OntologyEngTypeDetailOut)
async def link_type_goals(
    type_id: str, data: OntologyEngTypeLinkGoalsIn, service: ServiceDep
) -> OntologyEngTypeDetailOut:
    return await service.link_type_goals(type_id, data.goal_ids)


@router.delete("/types/{type_id}", status_code=204, response_class=Response)
async def delete_type(type_id: str, service: ServiceDep) -> Response:
    await service.delete_type(type_id)
    return Response(status_code=204)


@router.get(
    "/projects/{project_id}/versions/{version_id}/relations",
    response_model=list[OntologyEngRelationOut],
)
async def list_relations(
    project_id: str, version_id: str, service: ServiceDep
) -> list[OntologyEngRelationOut]:
    return await service.list_relations(project_id, version_id)


@router.post(
    "/projects/{project_id}/versions/{version_id}/relations",
    response_model=OntologyEngRelationOut,
    status_code=201,
)
async def create_relation(
    project_id: str,
    version_id: str,
    data: OntologyEngRelationCreate,
    service: ServiceDep,
) -> OntologyEngRelationOut:
    return await service.create_relation(project_id, version_id, data)


@router.get(
    "/projects/{project_id}/versions/{version_id}/relations/lookup",
    response_model=list[OntologyEngRelationOut],
)
async def lookup_relations(
    project_id: str,
    version_id: str,
    service: ServiceDep,
    name: str = Query(..., min_length=1),
) -> list[OntologyEngRelationOut]:
    return await service.find_relations_by_name(project_id, version_id, name)


@router.get("/relations/{relation_id}", response_model=OntologyEngRelationDetailOut)
async def get_relation(
    relation_id: str, service: ServiceDep
) -> OntologyEngRelationDetailOut:
    return await service.get_relation_detail(relation_id)


@router.put("/relations/{relation_id}/goals", response_model=OntologyEngRelationDetailOut)
async def link_relation_goals(
    relation_id: str, data: OntologyEngRelationLinkGoalsIn, service: ServiceDep
) -> OntologyEngRelationDetailOut:
    return await service.link_relation_goals(relation_id, data.goal_ids)


@router.post(
    "/relations/{relation_id}/edges",
    response_model=OntologyEngRelationEdgeOut,
    status_code=201,
)
async def create_relation_edge(
    relation_id: str,
    data: OntologyEngRelationEdgeCreate,
    service: ServiceDep,
) -> OntologyEngRelationEdgeOut:
    return await service.create_relation_edge(relation_id, data)


@router.get(
    "/projects/{project_id}/versions/{version_id}/goals",
    response_model=Page[OntologyEngGoalOut],
)
async def list_goals(
    project_id: str,
    version_id: str,
    service: ServiceDep,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=200),
    priority: str | None = None,
    verify_status: str | None = None,
) -> Page[OntologyEngGoalOut]:
    return await service.list_goals(
        project_id,
        version_id,
        page=page,
        size=size,
        priority=priority,
        verify_status=verify_status,
    )


@router.post(
    "/projects/{project_id}/versions/{version_id}/goals",
    response_model=OntologyEngGoalOut,
    status_code=201,
)
async def create_goal(
    project_id: str,
    version_id: str,
    data: OntologyEngGoalCreate,
    service: ServiceDep,
) -> OntologyEngGoalOut:
    return await service.create_goal(project_id, version_id, data)


@router.get("/goals/{goal_id}", response_model=OntologyEngGoalDetailOut)
async def get_goal(goal_id: str, service: ServiceDep) -> OntologyEngGoalDetailOut:
    return await service.get_goal_detail(goal_id)


@router.patch("/goals/{goal_id}", response_model=OntologyEngGoalOut)
async def update_goal(
    goal_id: str, data: OntologyEngGoalUpdate, service: ServiceDep
) -> OntologyEngGoalOut:
    return await service.update_goal(goal_id, data)


@router.put("/goals/{goal_id}/types", response_model=OntologyEngGoalDetailOut)
async def link_goal_types(
    goal_id: str, data: OntologyEngGoalLinkTypesIn, service: ServiceDep
) -> OntologyEngGoalDetailOut:
    return await service.link_goal_types(goal_id, data.type_ids)


@router.put("/goals/{goal_id}/relations", response_model=OntologyEngGoalDetailOut)
async def link_goal_relations(
    goal_id: str, data: OntologyEngGoalLinkRelationsIn, service: ServiceDep
) -> OntologyEngGoalDetailOut:
    return await service.link_goal_relations(goal_id, data.relation_ids)


@router.post(
    "/goals/{goal_id}/verifications",
    response_model=OntologyEngGoalDetailOut,
    status_code=201,
)
async def add_verification(
    goal_id: str, data: OntologyEngGoalVerificationCreate, service: ServiceDep
) -> OntologyEngGoalDetailOut:
    return await service.add_verification(goal_id, data)


@router.get(
    "/projects/{project_id}/enums",
    response_model=list[OntologyEngEnumOut],
)
async def list_enums(
    project_id: str,
    service: ServiceDep,
    include_global: bool = Query(True),
) -> list[OntologyEngEnumOut]:
    return await service.list_enums(project_id, include_global=include_global)


@router.post(
    "/projects/{project_id}/enums",
    response_model=OntologyEngEnumOut,
    status_code=201,
)
async def create_enum(
    project_id: str, data: OntologyEngEnumCreate, service: ServiceDep
) -> OntologyEngEnumOut:
    return await service.create_enum(project_id, data)


@router.get("/enums/{enum_id}", response_model=OntologyEngEnumDetailOut)
async def get_enum(enum_id: str, service: ServiceDep) -> OntologyEngEnumDetailOut:
    return await service.get_enum(enum_id)


@router.delete("/enums/{enum_id}", status_code=204, response_class=Response)
async def delete_enum(enum_id: str, service: ServiceDep) -> Response:
    await service.delete_enum(enum_id)
    return Response(status_code=204)


@router.get(
    "/enums/{enum_id}/items",
    response_model=list[OntologyEngEnumItemOut],
)
async def list_enum_items(
    enum_id: str,
    service: ServiceDep,
    enabled_only: bool = Query(False),
) -> list[OntologyEngEnumItemOut]:
    return await service.list_enum_items(enum_id, enabled_only=enabled_only)


@router.post(
    "/enums/{enum_id}/items",
    response_model=OntologyEngEnumItemOut,
    status_code=201,
)
async def create_enum_item(
    enum_id: str, data: OntologyEngEnumItemCreate, service: ServiceDep
) -> OntologyEngEnumItemOut:
    return await service.create_enum_item(enum_id, data)


@router.get(
    "/projects/{project_id}/business-datatypes",
    response_model=list[OntologyEngBusinessDatatypeOut],
)
async def list_business_datatypes(
    project_id: str,
    service: ServiceDep,
    include_global: bool = Query(True),
) -> list[OntologyEngBusinessDatatypeOut]:
    return await service.list_business_datatypes(
        project_id, include_global=include_global
    )


@router.post(
    "/projects/{project_id}/business-datatypes",
    response_model=OntologyEngBusinessDatatypeOut,
    status_code=201,
)
async def create_business_datatype(
    project_id: str,
    data: OntologyEngBusinessDatatypeCreate,
    service: ServiceDep,
) -> OntologyEngBusinessDatatypeOut:
    return await service.create_business_datatype(project_id, data)


@router.get(
    "/types/{type_id}/attrs",
    response_model=list[OntologyEngTypeAttrOut],
)
async def list_type_attrs(
    type_id: str, service: ServiceDep
) -> list[OntologyEngTypeAttrOut]:
    return await service.list_type_attrs(type_id)


@router.post(
    "/types/{type_id}/attrs",
    response_model=OntologyEngTypeAttrOut,
    status_code=201,
)
async def create_type_attr(
    type_id: str, data: OntologyEngTypeAttrCreate, service: ServiceDep
) -> OntologyEngTypeAttrOut:
    return await service.create_type_attr(type_id, data)


@router.post("/type-attrs/{attr_id}/validate")
async def validate_type_attr_value(
    attr_id: str, data: OntologyEngTypeAttrValueIn, service: ServiceDep
) -> dict[str, Any]:
    await service.validate_type_attr_value(attr_id, data.value)
    return {"ok": True}


@router.get(
    "/projects/{project_id}/versions/{version_id}/axioms",
    response_model=list[OntologyEngAxiomOut],
)
async def list_axioms(
    project_id: str, version_id: str, service: ServiceDep
) -> list[OntologyEngAxiomOut]:
    return await service.list_axioms(project_id, version_id)


@router.post(
    "/projects/{project_id}/versions/{version_id}/axioms",
    response_model=OntologyEngAxiomOut,
    status_code=201,
)
async def create_axiom(
    project_id: str,
    version_id: str,
    data: OntologyEngAxiomCreate,
    service: ServiceDep,
) -> OntologyEngAxiomOut:
    return await service.create_axiom(project_id, version_id, data)


@router.get(
    "/projects/{project_id}/versions/{version_id}/data-rules",
    response_model=list[OntologyEngDataRuleOut],
)
async def list_data_rules(
    project_id: str,
    version_id: str,
    service: ServiceDep,
    type_id: str | None = None,
) -> list[OntologyEngDataRuleOut]:
    return await service.list_data_rules(project_id, version_id, type_id=type_id)


@router.post(
    "/projects/{project_id}/versions/{version_id}/data-rules",
    response_model=OntologyEngDataRuleOut,
    status_code=201,
)
async def create_data_rule(
    project_id: str,
    version_id: str,
    data: OntologyEngDataRuleCreate,
    service: ServiceDep,
) -> OntologyEngDataRuleOut:
    return await service.create_data_rule(project_id, version_id, data)


@router.post(
    "/types/{type_id}/data-rules/evaluate",
    response_model=OntologyEngDataRuleEvaluateOut,
)
async def evaluate_data_rules(
    type_id: str, data: OntologyEngDataRuleEvaluateIn, service: ServiceDep
) -> OntologyEngDataRuleEvaluateOut:
    return await service.evaluate_data_rules(
        type_id, dict(data.attrs or {}), raise_on_error=False
    )


@router.get(
    "/projects/{project_id}/versions/{version_id}/ai-tasks",
    response_model=list[OntologyEngAiTaskOut],
)
async def list_ai_tasks(
    project_id: str, version_id: str, service: ServiceDep
) -> list[OntologyEngAiTaskOut]:
    return await service.list_ai_tasks(project_id, version_id)


@router.post(
    "/projects/{project_id}/versions/{version_id}/ai-tasks",
    response_model=OntologyEngAiTaskOut,
    status_code=201,
)
async def create_ai_task(
    project_id: str,
    version_id: str,
    data: OntologyEngAiTaskCreate,
    service: ServiceDep,
) -> OntologyEngAiTaskOut:
    return await service.create_ai_task(project_id, version_id, data)


@router.post(
    "/ai-tasks/{task_id}/upload",
    response_model=OntologyEngAiTaskOut,
)
async def upload_ai_task_file(
    task_id: str,
    service: ServiceDep,
    file: Annotated[UploadFile, File()],
) -> OntologyEngAiTaskOut:
    content = await file.read()
    return await service.attach_ai_task_upload(
        task_id,
        file_name=file.filename or "upload.bin",
        content=content,
        content_type=file.content_type,
    )


@router.post(
    "/ai-tasks/{task_id}/attach-document",
    response_model=OntologyEngAiTaskOut,
)
async def attach_ai_task_document(
    task_id: str,
    data: OntologyEngAiTaskAttachDocumentIn,
    service: ServiceDep,
) -> OntologyEngAiTaskOut:
    return await service.attach_ai_task_document(task_id, data.document_id)


@router.post(
    "/ai-tasks/{task_id}/parse",
    response_model=OntologyEngAiTaskOut,
)
async def start_ai_task_parse(
    task_id: str, service: ServiceDep
) -> OntologyEngAiTaskOut:
    return await service.start_ai_task_parse(task_id)


@router.get(
    "/ai-tasks/{task_id}/pipeline",
    response_model=OntologyEngAiPipelineOut,
)
async def get_ai_task_pipeline(
    task_id: str, service: ServiceDep
) -> OntologyEngAiPipelineOut:
    return await service.get_ai_pipeline(task_id)


@router.get(
    "/projects/{project_id}/versions/{version_id}/quality",
    response_model=OntologyEngQualityReportOut,
)
async def run_quality_check(
    project_id: str, version_id: str, service: ServiceDep
) -> OntologyEngQualityReportOut:
    return await service.run_quality_check(project_id, version_id)


@router.get(
    "/projects/{project_id}/versions/{version_id}/quality/runs/{run_id}/export",
    response_model=OntologyEngQualityExportOut,
)
async def export_quality_run(
    project_id: str, version_id: str, run_id: str, service: ServiceDep
) -> OntologyEngQualityExportOut:
    return await service.export_quality_run(project_id, version_id, run_id)


@router.get(
    "/ai-tasks/{task_id}/candidates/{candidate_id}/sources",
    response_model=list[OntologyEngAiEvidenceOut],
)
async def list_ai_candidate_sources(
    task_id: str, candidate_id: str, service: ServiceDep
) -> list[OntologyEngAiEvidenceOut]:
    return await service.list_ai_candidate_sources(task_id, candidate_id)


@router.post(
    "/ai-tasks/{task_id}/adopt",
    response_model=list[OntologyEngAiCandidateOut],
)
async def adopt_ai_candidates(
    task_id: str, data: OntologyEngAiAdoptIn, service: ServiceDep
) -> list[OntologyEngAiCandidateOut]:
    return await service.adopt_ai_candidates(task_id, data.candidate_ids)
