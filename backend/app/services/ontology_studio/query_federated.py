"""Single-source federated metric execution (mysql/postgres/mssql whitelist SQL)."""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.core.exceptions import ValidationAppError
from app.models.structured import StructuredSource
from app.schemas.semantic import (
    OpenExecutePlanOut,
    OpenPlanQueryOut,
    OpenQueryPlanGroupRow,
)
from app.services.structured.connectors.base import parse_connector_config

_AGG = frozenset({"sum", "avg", "count", "min", "max"})
_PROBEABLE = frozenset({"mysql", "postgres", "mssql"})
_SCOPE_FILTER = re.compile(
    r"(factory|org|plant|workshop|site|line|area)", re.IGNORECASE
)
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ACL_IN_LIMIT = 500
_JOIN_PREFERRED = (
    "work_order_id",
    "wo_id",
    "order_id",
    "production_order_id",
    "external_id",
    "id",
)

FederatedRunner = Callable[..., Any]


class FederatedAclFallback(Exception):
    """Signal execute() to fall back to mirror after ACL scope resolution fails."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def quote_ident(name: str, *, dialect: str) -> str:
    if not name or not _IDENT.match(name):
        raise ValidationAppError(
            "Invalid SQL identifier",
            detail={"name": name, "code": "bad_ident"},
        )
    if dialect == "mysql":
        return f"`{name}`"
    if dialect == "mssql":
        return f"[{name}]"
    return f'"{name}"'


def has_scope_filter(filters: dict[str, Any] | None, required: list[Any] | None) -> bool:
    keys = [str(k) for k in (filters or {})]
    keys.extend(str(r) for r in (required or []) if r)
    return any(_SCOPE_FILTER.search(k) for k in keys)


def _source_sql_ok(source: StructuredSource | None) -> str | None:
    """Return None if source has a probeable SQL connector, else a reason code."""
    if source is None:
        return "source_missing"
    try:
        cfg = parse_connector_config(dict(source.meta or {}))
    except ValidationAppError:
        return "bad_connector"
    if cfg is None or cfg.connector not in _PROBEABLE:
        return "not_sql_connector"
    return None


def federated_eligible(
    plan: OpenPlanQueryOut,
    source: StructuredSource | None,
    *,
    sources: dict[str, StructuredSource] | None = None,
) -> tuple[bool, str | None]:
    """Return (ok, reason_code).

    Multi-source is eligible when every operand source is SQL-probeable;
    execution then runs per-source AGG and merges in the app layer (no cross-DB JOIN).
    """
    if not plan.operands:
        return False, "no_operands"
    source_ids = {op.source_id for op in plan.operands}
    if None in source_ids or "" in source_ids:
        return False, "missing_source"
    for op in plan.operands:
        if not op.table_name or not op.column_name:
            return False, "missing_mapping_column"
        if (op.aggregation or "").lower() not in _AGG:
            return False, "bad_aggregation"

    if len(source_ids) == 1:
        bad = _source_sql_ok(source)
        return (True, None) if bad is None else (False, bad)

    # multi_source: require a full source map (or fall back to rejecting)
    if sources is None:
        return False, "multi_source"
    for sid in source_ids:
        bad = _source_sql_ok(sources.get(str(sid)))
        if bad is not None:
            return False, bad
    return True, None


def is_multi_source_plan(plan: OpenPlanQueryOut) -> bool:
    ids = {op.source_id for op in plan.operands if op.source_id}
    return len(ids) > 1


def _agg_sql(how: str, col_sql: str) -> str:
    h = how.lower()
    if h == "sum":
        return f"SUM({col_sql})"
    if h == "avg":
        return f"AVG({col_sql})"
    if h == "count":
        return f"COUNT({col_sql})"
    if h == "min":
        return f"MIN({col_sql})"
    if h == "max":
        return f"MAX({col_sql})"
    raise ValidationAppError(f"Unsupported aggregation: {how}")


def resolve_filter_column(
    *,
    filter_key: str,
    table_name: str,
    column_by_attr: dict[str, str],
    column_names: set[str],
) -> str | None:
    """Map a metric filter key to a physical column on this table."""
    key = filter_key.strip()
    if key in column_by_attr:
        return column_by_attr[key]
    if key in column_names:
        return key
    # attribute name without table prefix
    if key in column_by_attr.values():
        return key
    return None


def scope_filter_keys(filters: dict[str, Any] | None) -> list[str]:
    return [str(k) for k in (filters or {}) if _SCOPE_FILTER.search(str(k))]


def _append_acl_in(
    *,
    dialect: str,
    where: list[str],
    params: list[Any],
    filter_columns: dict[str, str],
    acl_scope_values: dict[str, list[Any]] | None,
    table_prefix: str = "",
) -> None:
    if not acl_scope_values:
        return
    prefix = f"{table_prefix}." if table_prefix else ""
    for fkey, values in acl_scope_values.items():
        phys = filter_columns.get(fkey)
        if not phys or not values:
            continue
        placeholders = ", ".join(["%s"] * len(values))
        where.append(
            f"{prefix}{quote_ident(phys, dialect=dialect)} IN ({placeholders})"
        )
        params.extend(values)


def build_aggregate_query(
    *,
    dialect: str,
    table: str,
    column: str,
    aggregation: str,
    filters: dict[str, Any],
    filter_columns: dict[str, str],
    group_columns: list[tuple[str, str]],
    time_column: str | None,
    time_from: datetime | None,
    time_to: datetime | None,
    max_rows: int,
    acl_scope_values: dict[str, list[Any]] | None = None,
) -> tuple[str, list[Any]]:
    """Build parameterized AGG SQL. group_columns: list of (alias, physical_col)."""
    table_sql = quote_ident(table, dialect=dialect)
    col_sql = quote_ident(column, dialect=dialect)
    select_parts = [_agg_sql(aggregation, col_sql) + " AS metric_value"]
    group_sqls: list[str] = []
    for alias, phys in group_columns:
        q = quote_ident(phys, dialect=dialect)
        select_parts.append(f"{q} AS {quote_ident(alias, dialect=dialect)}")
        group_sqls.append(q)

    where: list[str] = []
    params: list[Any] = []
    for fkey, fval in filters.items():
        phys = filter_columns.get(fkey)
        if not phys:
            continue
        where.append(f"{quote_ident(phys, dialect=dialect)} = %s")
        params.append(fval)

    _append_acl_in(
        dialect=dialect,
        where=where,
        params=params,
        filter_columns=filter_columns,
        acl_scope_values=acl_scope_values,
    )

    if time_column and (time_from or time_to):
        tq = quote_ident(time_column, dialect=dialect)
        if time_from is not None:
            where.append(f"{tq} >= %s")
            params.append(time_from)
        if time_to is not None:
            where.append(f"{tq} <= %s")
            params.append(time_to)

    sql = f"SELECT {', '.join(select_parts)} FROM {table_sql}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if group_sqls:
        sql += " GROUP BY " + ", ".join(group_sqls)
    if dialect == "mssql":
        sql = f"SELECT TOP ({int(max_rows)}) * FROM ({sql}) AS _fed"
    else:
        sql += f" LIMIT {int(max_rows)}"
    return sql, params


def pick_join_column(
    left_cols: set[str], right_cols: set[str]
) -> str | None:
    """Only preferred join keys — never fall back to scope/metric columns."""
    common = {c for c in left_cols if c in right_cols}
    for pref in _JOIN_PREFERRED:
        if pref in common:
            return pref
    return None


def build_join_ratio_query(
    *,
    dialect: str,
    left_table: str,
    left_column: str,
    left_agg: str,
    right_table: str,
    right_column: str,
    right_agg: str,
    join_column: str,
    filters: dict[str, Any],
    left_filter_columns: dict[str, str],
    right_filter_columns: dict[str, str],
    group_columns: list[tuple[str, str]],
    # group on left table physical cols: (alias, phys)
    max_rows: int,
    acl_scope_values: dict[str, list[Any]] | None = None,
) -> tuple[str, list[Any]]:
    """INNER JOIN two tables for ratio numerator/denominator in one round-trip."""
    lt = quote_ident(left_table, dialect=dialect)
    rt = quote_ident(right_table, dialect=dialect)
    jc = quote_ident(join_column, dialect=dialect)
    select_parts = [
        _agg_sql(left_agg, f"l.{quote_ident(left_column, dialect=dialect)}")
        + " AS numerator",
        _agg_sql(right_agg, f"r.{quote_ident(right_column, dialect=dialect)}")
        + " AS denominator",
    ]
    group_sqls: list[str] = []
    for alias, phys in group_columns:
        q = f"l.{quote_ident(phys, dialect=dialect)}"
        select_parts.append(f"{q} AS {quote_ident(alias, dialect=dialect)}")
        group_sqls.append(q)

    where: list[str] = []
    params: list[Any] = []
    for fkey, fval in filters.items():
        lp = left_filter_columns.get(fkey)
        rp = right_filter_columns.get(fkey)
        if lp:
            where.append(f"l.{quote_ident(lp, dialect=dialect)} = %s")
            params.append(fval)
        if rp:
            where.append(f"r.{quote_ident(rp, dialect=dialect)} = %s")
            params.append(fval)

    _append_acl_in(
        dialect=dialect,
        where=where,
        params=params,
        filter_columns=left_filter_columns,
        acl_scope_values=acl_scope_values,
        table_prefix="l",
    )

    sql = (
        f"SELECT {', '.join(select_parts)} FROM {lt} l "
        f"INNER JOIN {rt} r ON l.{jc} = r.{jc}"
    )
    if where:
        sql += " WHERE " + " AND ".join(where)
    if group_sqls:
        sql += " GROUP BY " + ", ".join(group_sqls)
    if dialect == "mssql":
        sql = f"SELECT TOP ({int(max_rows)}) * FROM ({sql}) AS _fed"
    else:
        sql += f" LIMIT {int(max_rows)}"
    return sql, params


def _mysql_run(sql: str, params: list[Any], connect_kwargs: dict[str, Any]) -> list[dict[str, Any]]:
    import pymysql
    from pymysql.cursors import DictCursor

    conn = pymysql.connect(cursorclass=DictCursor, **connect_kwargs)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = list(cur.fetchall() or [])
        return [dict(r) for r in rows]
    finally:
        conn.close()


async def _postgres_run(
    sql: str, params: list[Any], connect_kwargs: dict[str, Any]
) -> list[dict[str, Any]]:
    import asyncpg

    # asyncpg uses $1 style — convert %s
    parts = sql.split("%s")
    pg_sql = "".join(
        f"{parts[i]}${i + 1}" if i < len(parts) - 1 else parts[i]
        for i in range(len(parts))
    )
    conn = await asyncpg.connect(**connect_kwargs)
    try:
        rows = await conn.fetch(pg_sql, *params)
        return [dict(r) for r in rows]
    finally:
        await conn.close()


def _mssql_run(sql: str, params: list[Any], connect_kwargs: dict[str, Any]) -> list[dict[str, Any]]:
    import pymssql

    conn = pymssql.connect(**connect_kwargs)
    try:
        cur = conn.cursor(as_dict=True)
        # pymssql uses %s
        cur.execute(sql, tuple(params))
        rows = list(cur.fetchall() or [])
        cur.close()
        return [dict(r) for r in rows]
    finally:
        conn.close()


async def run_sql(
    *,
    dialect: str,
    sql: str,
    params: list[Any],
    source: StructuredSource,
    runner: FederatedRunner | None = None,
) -> list[dict[str, Any]]:
    if runner is not None:
        result = runner(dialect=dialect, sql=sql, params=params, source=source)
        if asyncio.iscoroutine(result):
            return await result
        return list(result)

    cfg = parse_connector_config(dict(source.meta or {}))
    assert cfg is not None
    if dialect == "mysql" and cfg.mysql is not None:
        from app.services.structured.connectors.mysql import resolve_mysql_password

        mysql = cfg.mysql
        password = resolve_mysql_password(
            password=mysql.password, password_env=mysql.password_env
        )
        return await asyncio.to_thread(
            _mysql_run,
            sql,
            params,
            {
                "host": mysql.host,
                "port": mysql.port,
                "user": mysql.user,
                "password": password,
                "database": mysql.database,
                "charset": mysql.charset or "utf8mb4",
                "connect_timeout": mysql.connect_timeout_seconds,
            },
        )
    if dialect == "postgres" and cfg.postgres is not None:
        from app.services.structured.connectors.postgres import resolve_postgres_password

        pg = cfg.postgres
        password = resolve_postgres_password(
            password=pg.password, password_env=pg.password_env
        )
        return await _postgres_run(
            sql,
            params,
            {
                "host": pg.host,
                "port": pg.port,
                "user": pg.user,
                "password": password,
                "database": pg.database,
                "timeout": pg.connect_timeout_seconds,
            },
        )
    if dialect == "mssql" and cfg.mssql is not None:
        from app.services.structured.connectors.mssql import resolve_mssql_password

        ms = cfg.mssql
        password = resolve_mssql_password(
            password=ms.password, password_env=ms.password_env
        )
        return await asyncio.to_thread(
            _mssql_run,
            sql,
            params,
            {
                "server": ms.host,
                "port": ms.port,
                "user": ms.user,
                "password": password,
                "database": ms.database,
                "login_timeout": ms.connect_timeout_seconds,
            },
        )
    raise ValidationAppError(
        "Federated connector not configured",
        detail={"code": "federated_unavailable", "dialect": dialect},
    )


def _to_float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    try:
        return float(str(raw).strip().replace(",", ""))
    except ValueError:
        return None


def require_filters_resolved(
    *,
    filters: dict[str, Any],
    filter_columns: dict[str, str],
    table: str,
) -> None:
    """Hard-fail when a requested filter cannot be bound to a physical column.

    Silent WHERE drops would return unscoped aggregates and look successful.
    """
    missing = sorted(str(k) for k in (filters or {}) if str(k) not in filter_columns)
    if not missing:
        return
    raise ValidationAppError(
        "Federated filter column not resolved on table",
        detail={
            "code": "federated_filter_unresolved",
            "filters": missing,
            "table": table,
            "hint": (
                "Filter mapping may be invalid or missing; "
                "heal/remap drift before execute"
            ),
        },
    )


def _filter_columns_for_table(
    *,
    table: str,
    filters: dict[str, Any],
    column_index: dict[str, dict[str, str]],
    table_columns: dict[str, set[str]],
    acl_scope_values: dict[str, list[Any]] | None,
    require_all: bool = True,
) -> dict[str, str]:
    col_map = column_index.get(table) or {}
    cols = table_columns.get(table) or set()
    keys = set(filters or {})
    if acl_scope_values:
        keys.update(acl_scope_values.keys())
    out: dict[str, str] = {}
    for fk in keys:
        phys = resolve_filter_column(
            filter_key=fk,
            table_name=table,
            column_by_attr=col_map,
            column_names=cols,
        )
        if phys:
            out[fk] = phys
    if require_all and filters:
        require_filters_resolved(
            filters=filters, filter_columns=out, table=table
        )
    return out


def _group_columns_for_table(
    *,
    table: str,
    plan: OpenPlanQueryOut,
    column_index: dict[str, dict[str, str]],
    table_columns: dict[str, set[str]],
    group_physical: dict[str, dict[str, str]],
) -> list[tuple[str, str]]:
    col_map = column_index.get(table) or {}
    cols = table_columns.get(table) or set()
    gmap = group_physical.get(table) or {}
    group_columns: list[tuple[str, str]] = []
    for gname in plan.group_by:
        phys = gmap.get(gname) or resolve_filter_column(
            filter_key=gname,
            table_name=table,
            column_by_attr=col_map,
            column_names=cols,
        )
        if not phys:
            raise ValidationAppError(
                "Federated group_by column not resolved on table",
                detail={
                    "code": "federated_group_unresolved",
                    "group_by": gname,
                    "table": table,
                },
            )
        group_columns.append((gname, phys))
    return group_columns


def compile_federated_statements(
    *,
    dialect: str,
    plan: OpenPlanQueryOut,
    column_index: dict[str, dict[str, str]],
    table_columns: dict[str, set[str]],
    time_columns_by_table: dict[str, str | None],
    group_physical: dict[str, dict[str, str]],
    acl_scope_values: dict[str, list[Any]] | None = None,
) -> list[dict[str, Any]]:
    """Dry-run SQL compile (no runner). Returns list of statement dicts."""
    statements: list[dict[str, Any]] = []
    by_role = {op.role: op for op in plan.operands}
    left_op = by_role.get("numerator")
    right_op = by_role.get("denominator")
    join_col: str | None = None
    if (
        plan.aggregation == "ratio"
        and left_op is not None
        and right_op is not None
        and left_op.table_name
        and right_op.table_name
        and left_op.table_name != right_op.table_name
    ):
        join_col = resolve_join_column(
            left_table=left_op.table_name,
            right_table=right_op.table_name,
            column_index=column_index,
            table_columns=table_columns,
        )

    if join_col and left_op is not None and right_op is not None:
        assert left_op.table_name and left_op.column_name
        assert right_op.table_name and right_op.column_name
        group_columns = _group_columns_for_table(
            table=left_op.table_name,
            plan=plan,
            column_index=column_index,
            table_columns=table_columns,
            group_physical=group_physical,
        )
        sql, params = build_join_ratio_query(
            dialect=dialect,
            left_table=left_op.table_name,
            left_column=left_op.column_name,
            left_agg=left_op.aggregation,
            right_table=right_op.table_name,
            right_column=right_op.column_name,
            right_agg=right_op.aggregation,
            join_column=join_col,
            filters=plan.filters or {},
            left_filter_columns=_filter_columns_for_table(
                table=left_op.table_name,
                filters=plan.filters or {},
                column_index=column_index,
                table_columns=table_columns,
                acl_scope_values=acl_scope_values,
            ),
            right_filter_columns=_filter_columns_for_table(
                table=right_op.table_name,
                filters=plan.filters or {},
                column_index=column_index,
                table_columns=table_columns,
                acl_scope_values=acl_scope_values,
            ),
            group_columns=group_columns,
            max_rows=plan.max_rows,
            acl_scope_values=acl_scope_values,
        )
        statements.append(
            {
                "kind": "join",
                "role": "ratio",
                "table_name": f"{left_op.table_name}|{right_op.table_name}",
                "sql": sql,
                "params": params,
            }
        )
        return statements

    for op in plan.operands:
        assert op.table_name and op.column_name
        table = op.table_name
        group_columns = _group_columns_for_table(
            table=table,
            plan=plan,
            column_index=column_index,
            table_columns=table_columns,
            group_physical=group_physical,
        )
        sql, params = build_aggregate_query(
            dialect=dialect,
            table=table,
            column=op.column_name,
            aggregation=op.aggregation,
            filters=plan.filters or {},
            filter_columns=_filter_columns_for_table(
                table=table,
                filters=plan.filters or {},
                column_index=column_index,
                table_columns=table_columns,
                acl_scope_values=acl_scope_values,
            ),
            group_columns=group_columns,
            time_column=time_columns_by_table.get(table),
            time_from=plan.time_from,
            time_to=plan.time_to,
            max_rows=plan.max_rows,
            acl_scope_values=acl_scope_values,
        )
        statements.append(
            {
                "kind": "aggregate",
                "role": op.role,
                "table_name": table,
                "sql": sql,
                "params": params,
            }
        )
    return statements


def resolve_join_column(
    *,
    left_table: str,
    right_table: str,
    column_index: dict[str, dict[str, str]],
    table_columns: dict[str, set[str]],
) -> str | None:
    left_cols = table_columns.get(left_table) or set()
    right_cols = table_columns.get(right_table) or set()
    join_col = pick_join_column(left_cols, right_cols)
    if join_col:
        return join_col
    left_phys = set((column_index.get(left_table) or {}).values())
    right_phys = set((column_index.get(right_table) or {}).values())
    return pick_join_column(left_phys, right_phys)


async def execute_federated(
    *,
    plan: OpenPlanQueryOut,
    source: StructuredSource,
    column_index: dict[str, dict[str, str]],
    # column_index[table][attribute_name|column_name] = physical column
    table_columns: dict[str, set[str]],
    time_columns_by_table: dict[str, str | None],
    group_physical: dict[str, dict[str, str]],
    # group_physical[table][group_alias] = physical column (optional)
    required_filters: list[Any] | None = None,
    runner: FederatedRunner | None = None,
    acl_scope_values: dict[str, list[Any]] | None = None,
) -> OpenExecutePlanOut:
    cfg = parse_connector_config(dict(source.meta or {}))
    if cfg is None or cfg.connector not in _PROBEABLE:
        raise ValidationAppError(
            "Federated execution requires mysql/postgres/mssql connector",
            detail={"code": "federated_unavailable"},
        )
    dialect = cfg.connector
    started = time.monotonic()
    warnings = list(plan.warnings or [])
    if acl_scope_values:
        warnings.append(
            {
                "code": "federated_acl_injected",
                "keys": {
                    k: len(v) for k, v in acl_scope_values.items()
                },
            }
        )

    # Empty ACL scope → no readable keys; short-circuit without source query
    if acl_scope_values is not None and any(
        len(v) == 0 for v in acl_scope_values.values()
    ):
        plan_out = plan.model_copy(update={"warnings": warnings})
        return OpenExecutePlanOut(
            metric_code=plan.metric_code,
            value=None,
            unit=plan.lineage.unit,
            groups=[],
            scanned_rows=0,
            truncated=False,
            elapsed_ms=int((time.monotonic() - started) * 1000),
            filters=plan.filters,
            group_by=plan.group_by,
            time_grain=plan.time_grain,
            lineage=plan.lineage,
            plan=plan_out,
            execution_backend="federated",
        )

    role_rows: dict[str, list[tuple[tuple[str, ...], float]]] = {
        op.role: [] for op in plan.operands
    }
    scanned = 0
    used_join = False

    by_role = {op.role: op for op in plan.operands}
    left_op = by_role.get("numerator")
    right_op = by_role.get("denominator")
    join_col: str | None = None
    if (
        plan.aggregation == "ratio"
        and left_op is not None
        and right_op is not None
        and left_op.table_name
        and right_op.table_name
        and left_op.table_name != right_op.table_name
    ):
        join_col = resolve_join_column(
            left_table=left_op.table_name,
            right_table=right_op.table_name,
            column_index=column_index,
            table_columns=table_columns,
        )

    if join_col and left_op is not None and right_op is not None:
        assert left_op.table_name and left_op.column_name
        assert right_op.table_name and right_op.column_name
        group_columns = _group_columns_for_table(
            table=left_op.table_name,
            plan=plan,
            column_index=column_index,
            table_columns=table_columns,
            group_physical=group_physical,
        )
        left_fc = _filter_columns_for_table(
            table=left_op.table_name,
            filters=plan.filters or {},
            column_index=column_index,
            table_columns=table_columns,
            acl_scope_values=acl_scope_values,
        )
        right_fc = _filter_columns_for_table(
            table=right_op.table_name,
            filters=plan.filters or {},
            column_index=column_index,
            table_columns=table_columns,
            acl_scope_values=acl_scope_values,
        )
        try:
            sql, params = build_join_ratio_query(
                dialect=dialect,
                left_table=left_op.table_name,
                left_column=left_op.column_name,
                left_agg=left_op.aggregation,
                right_table=right_op.table_name,
                right_column=right_op.column_name,
                right_agg=right_op.aggregation,
                join_column=join_col,
                filters=plan.filters or {},
                left_filter_columns=left_fc,
                right_filter_columns=right_fc,
                group_columns=group_columns,
                max_rows=plan.max_rows,
                acl_scope_values=acl_scope_values,
            )
            rows = await run_sql(
                dialect=dialect, sql=sql, params=params, source=source, runner=runner
            )
            scanned += len(rows)
            for row in rows:
                gvals = tuple(str(row.get(g) or "") for g, _ in group_columns)
                n = _to_float(row.get("numerator"))
                d = _to_float(row.get("denominator"))
                if n is not None:
                    role_rows["numerator"].append((gvals, n))
                if d is not None:
                    role_rows["denominator"].append((gvals, d))
            warnings.append(
                {"code": "federated_join", "join_column": join_col}
            )
            used_join = True
        except Exception:
            used_join = False
            role_rows = {op.role: [] for op in plan.operands}
            scanned = 0

    if not used_join:
        for op in plan.operands:
            assert op.table_name and op.column_name
            table = op.table_name
            filter_columns = _filter_columns_for_table(
                table=table,
                filters=plan.filters or {},
                column_index=column_index,
                table_columns=table_columns,
                acl_scope_values=acl_scope_values,
            )
            group_columns = _group_columns_for_table(
                table=table,
                plan=plan,
                column_index=column_index,
                table_columns=table_columns,
                group_physical=group_physical,
            )
            time_col = time_columns_by_table.get(table)
            sql, params = build_aggregate_query(
                dialect=dialect,
                table=table,
                column=op.column_name,
                aggregation=op.aggregation,
                filters=plan.filters or {},
                filter_columns=filter_columns,
                group_columns=group_columns,
                time_column=time_col,
                time_from=plan.time_from,
                time_to=plan.time_to,
                max_rows=plan.max_rows,
                acl_scope_values=acl_scope_values,
            )
            rows = await run_sql(
                dialect=dialect, sql=sql, params=params, source=source, runner=runner
            )
            scanned += len(rows)
            for row in rows:
                gvals = tuple(str(row.get(g) or "") for g, _ in group_columns)
                val = _to_float(row.get("metric_value"))
                if val is None:
                    continue
                role_rows[op.role].append((gvals, val))

            elapsed_ms = int((time.monotonic() - started) * 1000)
            if elapsed_ms > plan.timeout_ms:
                warnings.append(
                    {"code": "federated_timeout", "elapsed_ms": elapsed_ms}
                )
                break

    # Merge groups
    keys: set[tuple[str, ...]] = set()
    for pairs in role_rows.values():
        keys.update(k for k, _ in pairs)

    def _role_value(role: str, key: tuple[str, ...]) -> float | None:
        vals = [v for k, v in role_rows.get(role, []) if k == key]
        if not vals:
            return None
        return float(sum(vals))

    groups_out: list[OpenQueryPlanGroupRow] = []
    overall_detail: dict[str, float | None] = {}

    if plan.group_by:
        for key in sorted(keys):
            detail: dict[str, float | None] = {}
            for op in plan.operands:
                detail[op.role] = _role_value(op.role, key)
            if plan.aggregation == "ratio":
                n = detail.get("numerator")
                d = detail.get("denominator")
                value = (
                    None
                    if n is None or d is None or d == 0
                    else float(n) / float(d)
                )
            else:
                value = detail.get("value")
            if plan.lineage.precision is not None and value is not None:
                value = round(value, plan.lineage.precision)
            groups_out.append(
                OpenQueryPlanGroupRow(
                    group={g: key[i] for i, g in enumerate(plan.group_by)},
                    value=value,
                    detail=detail,
                )
            )

    for op in plan.operands:
        vals = [v for _, v in role_rows.get(op.role, [])]
        overall_detail[op.role] = float(sum(vals)) if vals else None

    if plan.aggregation == "ratio":
        n = overall_detail.get("numerator")
        d = overall_detail.get("denominator")
        value = None if n is None or d is None or d == 0 else float(n) / float(d)
    else:
        value = overall_detail.get("value")
    if plan.lineage.precision is not None and value is not None:
        value = round(value, plan.lineage.precision)

    plan_out = plan.model_copy(update={"warnings": warnings})
    elapsed_ms = int((time.monotonic() - started) * 1000)
    return OpenExecutePlanOut(
        metric_code=plan.metric_code,
        value=value,
        unit=plan.lineage.unit,
        groups=groups_out,
        scanned_rows=scanned,
        truncated=any(w.get("code") == "federated_timeout" for w in warnings),
        elapsed_ms=elapsed_ms,
        filters=plan.filters,
        group_by=plan.group_by,
        time_grain=plan.time_grain,
        lineage=plan.lineage,
        plan=plan_out,
        execution_backend="federated",
    )


async def execute_federated_multi(
    *,
    plan: OpenPlanQueryOut,
    sources_by_id: dict[str, StructuredSource],
    column_index_by_source: dict[str, dict[str, dict[str, str]]],
    table_columns_by_source: dict[str, dict[str, set[str]]],
    time_columns_by_source: dict[str, dict[str, str | None]],
    group_physical_by_source: dict[str, dict[str, dict[str, str]]],
    runner: FederatedRunner | None = None,
    acl_scope_values: dict[str, list[Any]] | None = None,
) -> OpenExecutePlanOut:
    """Per-source AGG + app-layer ratio merge (no cross-DB SQL JOIN)."""
    started = time.monotonic()
    warnings = list(plan.warnings or [])
    warnings.append(
        {
            "code": "federated_multi_source",
            "source_ids": sorted({str(op.source_id) for op in plan.operands if op.source_id}),
        }
    )
    if acl_scope_values:
        warnings.append(
            {
                "code": "federated_acl_injected",
                "keys": {k: len(v) for k, v in acl_scope_values.items()},
            }
        )
    if acl_scope_values is not None and any(
        len(v) == 0 for v in acl_scope_values.values()
    ):
        plan_out = plan.model_copy(update={"warnings": warnings})
        return OpenExecutePlanOut(
            metric_code=plan.metric_code,
            value=None,
            unit=plan.lineage.unit,
            groups=[],
            scanned_rows=0,
            truncated=False,
            elapsed_ms=int((time.monotonic() - started) * 1000),
            filters=plan.filters,
            group_by=plan.group_by,
            time_grain=plan.time_grain,
            lineage=plan.lineage,
            plan=plan_out,
            execution_backend="federated",
        )

    role_rows: dict[str, list[tuple[tuple[str, ...], float]]] = {
        op.role: [] for op in plan.operands
    }
    scanned = 0

    for op in plan.operands:
        sid = str(op.source_id)
        source = sources_by_id.get(sid)
        if source is None:
            raise ValidationAppError(
                "Federated source not found",
                detail={"source_id": sid, "code": "federated_unavailable"},
            )
        cfg = parse_connector_config(dict(source.meta or {}))
        if cfg is None or cfg.connector not in _PROBEABLE:
            raise ValidationAppError(
                "Federated execution requires mysql/postgres/mssql connector",
                detail={"code": "federated_unavailable", "source_id": sid},
            )
        dialect = cfg.connector
        assert op.table_name and op.column_name
        table = op.table_name
        column_index = column_index_by_source.get(sid) or {}
        table_columns = table_columns_by_source.get(sid) or {}
        time_columns_by_table = time_columns_by_source.get(sid) or {}
        group_physical = group_physical_by_source.get(sid) or {}
        filter_columns = _filter_columns_for_table(
            table=table,
            filters=plan.filters or {},
            column_index=column_index,
            table_columns=table_columns,
            acl_scope_values=acl_scope_values,
        )
        group_columns = _group_columns_for_table(
            table=table,
            plan=plan,
            column_index=column_index,
            table_columns=table_columns,
            group_physical=group_physical,
        )
        sql, params = build_aggregate_query(
            dialect=dialect,
            table=table,
            column=op.column_name,
            aggregation=op.aggregation,
            filters=plan.filters or {},
            filter_columns=filter_columns,
            group_columns=group_columns,
            time_column=time_columns_by_table.get(table),
            time_from=plan.time_from,
            time_to=plan.time_to,
            max_rows=plan.max_rows,
            acl_scope_values=acl_scope_values,
        )
        rows = await run_sql(
            dialect=dialect, sql=sql, params=params, source=source, runner=runner
        )
        scanned += len(rows)
        for row in rows:
            gvals = tuple(str(row.get(g) or "") for g, _ in group_columns)
            val = _to_float(row.get("metric_value"))
            if val is None:
                continue
            role_rows[op.role].append((gvals, val))
        elapsed_ms = int((time.monotonic() - started) * 1000)
        if elapsed_ms > plan.timeout_ms:
            warnings.append({"code": "federated_timeout", "elapsed_ms": elapsed_ms})
            break

    keys: set[tuple[str, ...]] = set()
    for pairs in role_rows.values():
        keys.update(k for k, _ in pairs)

    def _role_value(role: str, key: tuple[str, ...]) -> float | None:
        vals = [v for k, v in role_rows.get(role, []) if k == key]
        if not vals:
            return None
        return float(sum(vals))

    groups_out: list[OpenQueryPlanGroupRow] = []
    overall_detail: dict[str, float | None] = {}

    if plan.group_by:
        for key in sorted(keys):
            detail: dict[str, float | None] = {}
            for op in plan.operands:
                detail[op.role] = _role_value(op.role, key)
            if plan.aggregation == "ratio":
                n = detail.get("numerator")
                d = detail.get("denominator")
                value = (
                    None
                    if n is None or d is None or d == 0
                    else float(n) / float(d)
                )
            else:
                value = detail.get("value")
            if plan.lineage.precision is not None and value is not None:
                value = round(value, plan.lineage.precision)
            groups_out.append(
                OpenQueryPlanGroupRow(
                    group={g: key[i] for i, g in enumerate(plan.group_by)},
                    value=value,
                    detail=detail,
                )
            )

    for op in plan.operands:
        vals = [v for _, v in role_rows.get(op.role, [])]
        overall_detail[op.role] = float(sum(vals)) if vals else None

    if plan.aggregation == "ratio":
        n = overall_detail.get("numerator")
        d = overall_detail.get("denominator")
        value = None if n is None or d is None or d == 0 else float(n) / float(d)
    else:
        value = overall_detail.get("value")
    if plan.lineage.precision is not None and value is not None:
        value = round(value, plan.lineage.precision)

    plan_out = plan.model_copy(update={"warnings": warnings})
    elapsed_ms = int((time.monotonic() - started) * 1000)
    return OpenExecutePlanOut(
        metric_code=plan.metric_code,
        value=value,
        unit=plan.lineage.unit,
        groups=groups_out,
        scanned_rows=scanned,
        truncated=any(w.get("code") == "federated_timeout" for w in warnings),
        elapsed_ms=elapsed_ms,
        filters=plan.filters,
        group_by=plan.group_by,
        time_grain=plan.time_grain,
        lineage=plan.lineage,
        plan=plan_out,
        execution_backend="federated",
    )
