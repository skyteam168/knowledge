"""Data access for ontology engineering projects."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ontology_eng import (
    OntologyEngAiTask,
    OntologyEngAxiom,
    OntologyEngBusinessDatatype,
    OntologyEngDataRule,
    OntologyEngDataRuleCondition,
    OntologyEngEnum,
    OntologyEngEnumItem,
    OntologyEngGoal,
    OntologyEngGoalRelationLink,
    OntologyEngGoalTypeLink,
    OntologyEngGoalVerification,
    OntologyEngRelation,
    OntologyEngRelationEdge,
    OntologyEngType,
    OntologyEngTypeAttr,
    OntologyProject,
    OntologyProjectVersion,
)


class OntologyEngRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_project(self, org_id: str, project_id: str) -> OntologyProject | None:
        return await self.session.scalar(
            select(OntologyProject).where(
                OntologyProject.org_id == org_id, OntologyProject.id == project_id
            )
        )

    async def get_project_by_name(
        self, org_id: str, name: str
    ) -> OntologyProject | None:
        return await self.session.scalar(
            select(OntologyProject).where(
                OntologyProject.org_id == org_id, OntologyProject.name == name
            )
        )

    async def get_project_by_namespace(
        self, org_id: str, namespace: str
    ) -> OntologyProject | None:
        return await self.session.scalar(
            select(OntologyProject).where(
                OntologyProject.org_id == org_id,
                OntologyProject.namespace == namespace,
            )
        )

    async def list_projects(self, org_id: str) -> list[OntologyProject]:
        result = await self.session.scalars(
            select(OntologyProject)
            .where(OntologyProject.org_id == org_id)
            .order_by(OntologyProject.created_at.desc())
        )
        return list(result.all())

    async def get_version(
        self, org_id: str, version_id: str
    ) -> OntologyProjectVersion | None:
        return await self.session.scalar(
            select(OntologyProjectVersion).where(
                OntologyProjectVersion.org_id == org_id,
                OntologyProjectVersion.id == version_id,
            )
        )

    async def get_version_by_label(
        self, org_id: str, project_id: str, version_label: str
    ) -> OntologyProjectVersion | None:
        return await self.session.scalar(
            select(OntologyProjectVersion).where(
                OntologyProjectVersion.org_id == org_id,
                OntologyProjectVersion.project_id == project_id,
                OntologyProjectVersion.version_label == version_label,
            )
        )

    async def list_versions(
        self, org_id: str, project_id: str
    ) -> list[OntologyProjectVersion]:
        result = await self.session.scalars(
            select(OntologyProjectVersion)
            .where(
                OntologyProjectVersion.org_id == org_id,
                OntologyProjectVersion.project_id == project_id,
            )
            .order_by(OntologyProjectVersion.created_at.asc())
        )
        return list(result.all())

    async def get_current_version(
        self, org_id: str, project_id: str
    ) -> OntologyProjectVersion | None:
        return await self.session.scalar(
            select(OntologyProjectVersion).where(
                OntologyProjectVersion.org_id == org_id,
                OntologyProjectVersion.project_id == project_id,
                OntologyProjectVersion.is_current.is_(True),
            )
        )

    async def clear_current(self, org_id: str, project_id: str) -> None:
        rows = await self.list_versions(org_id, project_id)
        for row in rows:
            if row.is_current:
                row.is_current = False

    async def get_type(self, org_id: str, type_id: str) -> OntologyEngType | None:
        return await self.session.scalar(
            select(OntologyEngType).where(
                OntologyEngType.org_id == org_id, OntologyEngType.id == type_id
            )
        )

    async def list_types(
        self, org_id: str, project_id: str, version_id: str
    ) -> list[OntologyEngType]:
        result = await self.session.scalars(
            select(OntologyEngType)
            .where(
                OntologyEngType.org_id == org_id,
                OntologyEngType.project_id == project_id,
                OntologyEngType.version_id == version_id,
            )
            .order_by(
                OntologyEngType.display_order.asc(),
                OntologyEngType.name.asc(),
            )
        )
        return list(result.all())

    async def list_type_goal_links_by_type(
        self, org_id: str, type_id: str
    ) -> list[OntologyEngGoalTypeLink]:
        result = await self.session.scalars(
            select(OntologyEngGoalTypeLink).where(
                OntologyEngGoalTypeLink.org_id == org_id,
                OntologyEngGoalTypeLink.type_id == type_id,
            )
        )
        return list(result.all())

    async def list_goals_for_type(
        self, org_id: str, type_id: str
    ) -> list[OntologyEngGoal]:
        links = await self.list_type_goal_links_by_type(org_id, type_id)
        if not links:
            return []
        ids = [link.goal_id for link in links]
        result = await self.session.scalars(
            select(OntologyEngGoal)
            .where(OntologyEngGoal.org_id == org_id, OntologyEngGoal.id.in_(ids))
            .order_by(OntologyEngGoal.created_at.desc())
        )
        return list(result.all())

    async def count_types(
        self, org_id: str, project_id: str, version_id: str
    ) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(OntologyEngType)
                .where(
                    OntologyEngType.org_id == org_id,
                    OntologyEngType.project_id == project_id,
                    OntologyEngType.version_id == version_id,
                )
            )
            or 0
        )

    async def get_relation(
        self, org_id: str, relation_id: str
    ) -> OntologyEngRelation | None:
        return await self.session.scalar(
            select(OntologyEngRelation).where(
                OntologyEngRelation.org_id == org_id,
                OntologyEngRelation.id == relation_id,
            )
        )

    async def list_relations(
        self, org_id: str, project_id: str, version_id: str
    ) -> list[OntologyEngRelation]:
        result = await self.session.scalars(
            select(OntologyEngRelation)
            .where(
                OntologyEngRelation.org_id == org_id,
                OntologyEngRelation.project_id == project_id,
                OntologyEngRelation.version_id == version_id,
            )
            .order_by(OntologyEngRelation.name.asc())
        )
        return list(result.all())

    async def find_relations_by_name(
        self, org_id: str, project_id: str, version_id: str, name: str
    ) -> list[OntologyEngRelation]:
        result = await self.session.scalars(
            select(OntologyEngRelation).where(
                OntologyEngRelation.org_id == org_id,
                OntologyEngRelation.project_id == project_id,
                OntologyEngRelation.version_id == version_id,
                or_(
                    OntologyEngRelation.name == name,
                    OntologyEngRelation.reverse_name == name,
                ),
            )
        )
        return list(result.all())

    async def list_relation_goal_links(
        self, org_id: str, relation_id: str
    ) -> list[OntologyEngGoalRelationLink]:
        result = await self.session.scalars(
            select(OntologyEngGoalRelationLink).where(
                OntologyEngGoalRelationLink.org_id == org_id,
                OntologyEngGoalRelationLink.relation_id == relation_id,
            )
        )
        return list(result.all())

    async def list_goals_for_relation(
        self, org_id: str, relation_id: str
    ) -> list[OntologyEngGoal]:
        links = await self.list_relation_goal_links(org_id, relation_id)
        if not links:
            return []
        ids = [link.goal_id for link in links]
        result = await self.session.scalars(
            select(OntologyEngGoal)
            .where(OntologyEngGoal.org_id == org_id, OntologyEngGoal.id.in_(ids))
            .order_by(OntologyEngGoal.created_at.desc())
        )
        return list(result.all())

    async def get_relation_edge(
        self, org_id: str, edge_id: str
    ) -> OntologyEngRelationEdge | None:
        return await self.session.scalar(
            select(OntologyEngRelationEdge).where(
                OntologyEngRelationEdge.org_id == org_id,
                OntologyEngRelationEdge.id == edge_id,
            )
        )

    async def list_relation_edges(
        self, org_id: str, relation_id: str
    ) -> list[OntologyEngRelationEdge]:
        result = await self.session.scalars(
            select(OntologyEngRelationEdge)
            .where(
                OntologyEngRelationEdge.org_id == org_id,
                OntologyEngRelationEdge.relation_id == relation_id,
            )
            .order_by(OntologyEngRelationEdge.created_at.asc())
        )
        return list(result.all())

    async def list_axioms(
        self, org_id: str, project_id: str, version_id: str
    ) -> list[OntologyEngAxiom]:
        result = await self.session.scalars(
            select(OntologyEngAxiom)
            .where(
                OntologyEngAxiom.org_id == org_id,
                OntologyEngAxiom.project_id == project_id,
                OntologyEngAxiom.version_id == version_id,
            )
            .order_by(OntologyEngAxiom.created_at.asc())
        )
        return list(result.all())

    async def get_axiom(
        self, org_id: str, axiom_id: str
    ) -> OntologyEngAxiom | None:
        return await self.session.scalar(
            select(OntologyEngAxiom).where(
                OntologyEngAxiom.org_id == org_id,
                OntologyEngAxiom.id == axiom_id,
            )
        )

    async def list_data_rules(
        self,
        org_id: str,
        project_id: str,
        version_id: str,
        *,
        type_id: str | None = None,
        enabled_only: bool = False,
    ) -> list[OntologyEngDataRule]:
        filters = [
            OntologyEngDataRule.org_id == org_id,
            OntologyEngDataRule.project_id == project_id,
            OntologyEngDataRule.version_id == version_id,
        ]
        if type_id:
            filters.append(OntologyEngDataRule.type_id == type_id)
        if enabled_only:
            filters.append(OntologyEngDataRule.enabled.is_(True))
        result = await self.session.scalars(
            select(OntologyEngDataRule)
            .where(*filters)
            .order_by(OntologyEngDataRule.created_at.asc())
        )
        return list(result.all())

    async def list_data_rules_for_type(
        self, org_id: str, type_id: str, *, enabled_only: bool = True
    ) -> list[OntologyEngDataRule]:
        filters = [
            OntologyEngDataRule.org_id == org_id,
            OntologyEngDataRule.type_id == type_id,
        ]
        if enabled_only:
            filters.append(OntologyEngDataRule.enabled.is_(True))
        result = await self.session.scalars(
            select(OntologyEngDataRule)
            .where(*filters)
            .order_by(OntologyEngDataRule.created_at.asc())
        )
        return list(result.all())

    async def get_data_rule(
        self, org_id: str, rule_id: str
    ) -> OntologyEngDataRule | None:
        return await self.session.scalar(
            select(OntologyEngDataRule).where(
                OntologyEngDataRule.org_id == org_id,
                OntologyEngDataRule.id == rule_id,
            )
        )

    async def list_data_rule_conditions(
        self, org_id: str, rule_id: str
    ) -> list[OntologyEngDataRuleCondition]:
        result = await self.session.scalars(
            select(OntologyEngDataRuleCondition)
            .where(
                OntologyEngDataRuleCondition.org_id == org_id,
                OntologyEngDataRuleCondition.rule_id == rule_id,
            )
            .order_by(
                OntologyEngDataRuleCondition.sort_order.asc(),
                OntologyEngDataRuleCondition.created_at.asc(),
            )
        )
        return list(result.all())

    async def find_types_by_name_current(
        self, org_id: str, name: str
    ) -> list[OntologyEngType]:
        """Types named ``name`` under any current project version (case-insensitive)."""
        needle = name.strip()
        result = await self.session.scalars(
            select(OntologyEngType)
            .join(
                OntologyProjectVersion,
                OntologyProjectVersion.id == OntologyEngType.version_id,
            )
            .where(
                OntologyEngType.org_id == org_id,
                OntologyEngType.name.ilike(needle),
                OntologyProjectVersion.is_current.is_(True),
                OntologyProjectVersion.enabled.is_(True),
            )
        )
        return list(result.all())

    async def get_goal(self, org_id: str, goal_id: str) -> OntologyEngGoal | None:
        return await self.session.scalar(
            select(OntologyEngGoal).where(
                OntologyEngGoal.org_id == org_id, OntologyEngGoal.id == goal_id
            )
        )

    async def list_goals(
        self,
        org_id: str,
        project_id: str,
        version_id: str,
        *,
        page: int,
        size: int,
        priority: str | None = None,
        verify_status: str | None = None,
    ) -> tuple[list[OntologyEngGoal], int]:
        filters = [
            OntologyEngGoal.org_id == org_id,
            OntologyEngGoal.project_id == project_id,
            OntologyEngGoal.version_id == version_id,
        ]
        if priority:
            filters.append(OntologyEngGoal.priority == priority)
        if verify_status:
            filters.append(OntologyEngGoal.verify_status == verify_status)
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(OntologyEngGoal).where(*filters)
            )
            or 0
        )
        result = await self.session.scalars(
            select(OntologyEngGoal)
            .where(*filters)
            .order_by(OntologyEngGoal.created_at.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
        return list(result.all()), total

    async def list_goal_type_links(
        self, org_id: str, goal_id: str
    ) -> list[OntologyEngGoalTypeLink]:
        result = await self.session.scalars(
            select(OntologyEngGoalTypeLink).where(
                OntologyEngGoalTypeLink.org_id == org_id,
                OntologyEngGoalTypeLink.goal_id == goal_id,
            )
        )
        return list(result.all())

    async def list_goal_relation_links(
        self, org_id: str, goal_id: str
    ) -> list[OntologyEngGoalRelationLink]:
        result = await self.session.scalars(
            select(OntologyEngGoalRelationLink).where(
                OntologyEngGoalRelationLink.org_id == org_id,
                OntologyEngGoalRelationLink.goal_id == goal_id,
            )
        )
        return list(result.all())

    async def list_goal_types(
        self, org_id: str, goal_id: str
    ) -> list[OntologyEngType]:
        links = await self.list_goal_type_links(org_id, goal_id)
        if not links:
            return []
        ids = [link.type_id for link in links]
        result = await self.session.scalars(
            select(OntologyEngType)
            .where(OntologyEngType.org_id == org_id, OntologyEngType.id.in_(ids))
            .order_by(OntologyEngType.name.asc())
        )
        return list(result.all())

    async def list_goal_relations(
        self, org_id: str, goal_id: str
    ) -> list[OntologyEngRelation]:
        links = await self.list_goal_relation_links(org_id, goal_id)
        if not links:
            return []
        ids = [link.relation_id for link in links]
        result = await self.session.scalars(
            select(OntologyEngRelation)
            .where(
                OntologyEngRelation.org_id == org_id,
                OntologyEngRelation.id.in_(ids),
            )
            .order_by(OntologyEngRelation.name.asc())
        )
        return list(result.all())

    async def list_verifications(
        self, org_id: str, goal_id: str
    ) -> list[OntologyEngGoalVerification]:
        result = await self.session.scalars(
            select(OntologyEngGoalVerification)
            .where(
                OntologyEngGoalVerification.org_id == org_id,
                OntologyEngGoalVerification.goal_id == goal_id,
            )
            .order_by(OntologyEngGoalVerification.created_at.asc())
        )
        return list(result.all())

    async def get_enum(self, org_id: str, enum_id: str) -> OntologyEngEnum | None:
        return await self.session.scalar(
            select(OntologyEngEnum).where(
                OntologyEngEnum.org_id == org_id, OntologyEngEnum.id == enum_id
            )
        )

    async def get_enum_by_name(
        self, org_id: str, project_id: str | None, name: str
    ) -> OntologyEngEnum | None:
        q = select(OntologyEngEnum).where(
            OntologyEngEnum.org_id == org_id,
            OntologyEngEnum.name == name,
        )
        if project_id is None:
            q = q.where(OntologyEngEnum.project_id.is_(None))
        else:
            q = q.where(OntologyEngEnum.project_id == project_id)
        return await self.session.scalar(q)

    async def list_enums(
        self, org_id: str, project_id: str | None, *, include_global: bool = True
    ) -> list[OntologyEngEnum]:
        filters = [OntologyEngEnum.org_id == org_id]
        if project_id is None:
            filters.append(OntologyEngEnum.project_id.is_(None))
        elif include_global:
            filters.append(
                or_(
                    OntologyEngEnum.project_id == project_id,
                    OntologyEngEnum.project_id.is_(None),
                )
            )
        else:
            filters.append(OntologyEngEnum.project_id == project_id)
        result = await self.session.scalars(
            select(OntologyEngEnum)
            .where(*filters)
            .order_by(OntologyEngEnum.name.asc())
        )
        return list(result.all())

    async def list_enum_items(
        self, org_id: str, enum_id: str, *, enabled_only: bool = False
    ) -> list[OntologyEngEnumItem]:
        filters = [
            OntologyEngEnumItem.org_id == org_id,
            OntologyEngEnumItem.enum_id == enum_id,
        ]
        if enabled_only:
            filters.append(OntologyEngEnumItem.enabled.is_(True))
        result = await self.session.scalars(
            select(OntologyEngEnumItem)
            .where(*filters)
            .order_by(
                OntologyEngEnumItem.sort_order.asc(),
                OntologyEngEnumItem.key.asc(),
            )
        )
        return list(result.all())

    async def get_enum_item_by_key(
        self, org_id: str, enum_id: str, key: str
    ) -> OntologyEngEnumItem | None:
        return await self.session.scalar(
            select(OntologyEngEnumItem).where(
                OntologyEngEnumItem.org_id == org_id,
                OntologyEngEnumItem.enum_id == enum_id,
                OntologyEngEnumItem.key == key,
            )
        )

    async def get_business_datatype(
        self, org_id: str, datatype_id: str
    ) -> OntologyEngBusinessDatatype | None:
        return await self.session.scalar(
            select(OntologyEngBusinessDatatype).where(
                OntologyEngBusinessDatatype.org_id == org_id,
                OntologyEngBusinessDatatype.id == datatype_id,
            )
        )

    async def get_business_datatype_by_name(
        self, org_id: str, project_id: str | None, name: str
    ) -> OntologyEngBusinessDatatype | None:
        q = select(OntologyEngBusinessDatatype).where(
            OntologyEngBusinessDatatype.org_id == org_id,
            OntologyEngBusinessDatatype.name == name,
        )
        if project_id is None:
            q = q.where(OntologyEngBusinessDatatype.project_id.is_(None))
        else:
            q = q.where(OntologyEngBusinessDatatype.project_id == project_id)
        return await self.session.scalar(q)

    async def list_business_datatypes(
        self, org_id: str, project_id: str | None, *, include_global: bool = True
    ) -> list[OntologyEngBusinessDatatype]:
        filters = [OntologyEngBusinessDatatype.org_id == org_id]
        if project_id is None:
            filters.append(OntologyEngBusinessDatatype.project_id.is_(None))
        elif include_global:
            filters.append(
                or_(
                    OntologyEngBusinessDatatype.project_id == project_id,
                    OntologyEngBusinessDatatype.project_id.is_(None),
                )
            )
        else:
            filters.append(OntologyEngBusinessDatatype.project_id == project_id)
        result = await self.session.scalars(
            select(OntologyEngBusinessDatatype)
            .where(*filters)
            .order_by(OntologyEngBusinessDatatype.name.asc())
        )
        return list(result.all())

    async def list_datatypes_by_enum(
        self, org_id: str, enum_id: str
    ) -> list[OntologyEngBusinessDatatype]:
        result = await self.session.scalars(
            select(OntologyEngBusinessDatatype)
            .where(
                OntologyEngBusinessDatatype.org_id == org_id,
                OntologyEngBusinessDatatype.enum_id == enum_id,
            )
            .order_by(OntologyEngBusinessDatatype.name.asc())
        )
        return list(result.all())

    async def get_type_attr(
        self, org_id: str, attr_id: str
    ) -> OntologyEngTypeAttr | None:
        return await self.session.scalar(
            select(OntologyEngTypeAttr).where(
                OntologyEngTypeAttr.org_id == org_id,
                OntologyEngTypeAttr.id == attr_id,
            )
        )

    async def get_type_attr_by_code(
        self, org_id: str, type_id: str, code: str
    ) -> OntologyEngTypeAttr | None:
        return await self.session.scalar(
            select(OntologyEngTypeAttr).where(
                OntologyEngTypeAttr.org_id == org_id,
                OntologyEngTypeAttr.type_id == type_id,
                OntologyEngTypeAttr.code == code,
            )
        )

    async def list_type_attrs(
        self, org_id: str, type_id: str
    ) -> list[OntologyEngTypeAttr]:
        result = await self.session.scalars(
            select(OntologyEngTypeAttr)
            .where(
                OntologyEngTypeAttr.org_id == org_id,
                OntologyEngTypeAttr.type_id == type_id,
            )
            .order_by(OntologyEngTypeAttr.code.asc())
        )
        return list(result.all())

    async def list_ai_tasks(
        self, org_id: str, project_id: str, version_id: str
    ) -> list[OntologyEngAiTask]:
        result = await self.session.scalars(
            select(OntologyEngAiTask)
            .where(
                OntologyEngAiTask.org_id == org_id,
                OntologyEngAiTask.project_id == project_id,
                OntologyEngAiTask.version_id == version_id,
            )
            .order_by(OntologyEngAiTask.created_at.desc())
        )
        return list(result.all())

    async def get_ai_task(
        self, org_id: str, task_id: str
    ) -> OntologyEngAiTask | None:
        return await self.session.scalar(
            select(OntologyEngAiTask).where(
                OntologyEngAiTask.org_id == org_id,
                OntologyEngAiTask.id == task_id,
            )
        )
