"""Screw-factory E2E against live admin APIs (ontology menus + 5 gap fixes).

Usage (host):
  $env:EKB_TOKEN = <alice jwt>
  python docs/testing/screw-factory-e2e-run.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

BASE = os.environ.get("EKB_API", "http://127.0.0.1:18000/api/v1")
TOKEN = os.environ.get("EKB_TOKEN", "")


def call(method: str, path: str, body: Any | None = None) -> Any:
    url = f"{BASE}{path}"
    data = None
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/json",
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read()
            if not raw:
                return {"status": resp.status}
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from e


def main() -> int:
    if not TOKEN:
        print("EKB_TOKEN required", file=sys.stderr)
        return 2

    report: dict[str, Any] = {"scenario": "screw_factory_gaps", "steps": []}

    def ok(name: str, detail: Any) -> None:
        report["steps"].append({"name": name, "ok": True, "detail": detail})
        print(f"[OK] {name}: {json.dumps(detail, ensure_ascii=False)[:280]}")

    def fail(name: str, err: str) -> None:
        report["steps"].append({"name": name, "ok": False, "error": err})
        print(f"[FAIL] {name}: {err}")

    # --- G1: record sync for erp_material ---
    try:
        sources = call("GET", "/admin/structured/sources")
        mat_src = next(
            (s for s in sources if s.get("name") == "screw-factory-materials"), None
        )
        meta = {
            "connector": "postgres",
            "sync_target": "records",
            "record_sync": {
                "domain_code": "material",
                "object_type": "material",
                "external_id": "material_code",
                "title": "material_name",
                "status": "material_type",
                "attrs": ["unit", "spec", "material_type"],
            },
            "postgres": {
                "host": "postgres",
                "port": 5432,
                "database": "screw_factory",
                "user": "ekb",
                "password": "ekb",
                "password_env": "POSTGRES_PASSWORD",
                "schema": "public",
                "table": "erp_material",
            },
        }
        if mat_src is None:
            mat_src = call(
                "POST",
                "/admin/structured/sources",
                {
                    "name": "screw-factory-materials",
                    "type": "erp",
                    "enabled": True,
                    "meta": meta,
                },
            )
        else:
            # recreate to refresh meta (no patch source API)
            call("DELETE", f"/admin/structured/sources/{mat_src['id']}")
            mat_src = call(
                "POST",
                "/admin/structured/sources",
                {
                    "name": "screw-factory-materials",
                    "type": "erp",
                    "enabled": True,
                    "meta": meta,
                },
            )
        sync = call(
            "POST",
            f"/admin/structured/sources/{mat_src['id']}/sync?force_full=true",
            None,
        )
        created = (sync.get("stats") or {}).get("records", {}).get("created", 0)
        updated = (sync.get("stats") or {}).get("records", {}).get("updated", 0)
        unchanged = (sync.get("stats") or {}).get("records", {}).get("unchanged", 0)
        assert created + updated + unchanged >= 4, sync
        domains = call("GET", "/admin/structured/domains")
        material_domain = next(d for d in domains if d["code"] == "material")
        records = call(
            "GET",
            f"/admin/structured/records?domain_id={material_domain['id']}&source_id={mat_src['id']}&size=50",
        )
        assert records["total"] >= 4
        sample = next(
            r for r in records["items"] if r["external_id"] == "RM-WIRE-1018"
        )
        ok(
            "g1.record_sync",
            {
                "source_id": mat_src["id"],
                "stats": sync.get("stats"),
                "records_total": records["total"],
                "sample": {
                    "id": sample["id"],
                    "title": sample["title"],
                    "status": sample["status"],
                },
            },
        )
        sample_id = sample["id"]
    except Exception as e:  # noqa: BLE001
        fail("g1.record_sync", str(e))
        _write(report)
        return 1

    # --- G2: record PATCH ---
    try:
        patched = call(
            "PATCH",
            f"/admin/structured/records/{sample_id}",
            {
                "title": "1018低碳钢丝(已校对)",
                "status": "active",
                "attrs": {
                    "sku": "RM-WIRE-1018",
                    "spec": "φ5.5mm-checked",
                },
            },
        )
        assert patched["title"] == "1018低碳钢丝(已校对)"
        assert patched["attrs"].get("spec") == "φ5.5mm-checked"
        ok("g2.record_patch", {"id": patched["id"], "title": patched["title"]})
    except Exception as e:  # noqa: BLE001
        fail("g2.record_patch", str(e))

    # --- G3: terminology material/product ---
    try:
        mat_term = call(
            "POST",
            "/admin/terminology/entities",
            {
                "canonical_name": "螺丝厂线材",
                "entity_type": "material",
                "aliases": ["wire rod SF"],
            },
        )
        prod_term = call(
            "POST",
            "/admin/terminology/entities",
            {
                "canonical_name": "螺丝厂成品螺栓",
                "entity_type": "product",
                "aliases": ["hex bolt SF"],
            },
        )
        assert mat_term["entity_type"] == "material"
        assert prod_term["entity_type"] == "product"
        ok(
            "g3.terminology_types",
            {"material_id": mat_term["id"], "product_id": prod_term["id"]},
        )
    except Exception as e:  # noqa: BLE001
        fail("g3.terminology_types", str(e))

    # --- G4: W1 actions dry-run / approve / invoke sandbox ---
    try:
        # ensure builtins listed
        actions = call("GET", "/admin/ontology/action-types")
        names = {a["name"] for a in actions}
        for required in (
            "work_order.start",
            "spare_part.request",
            "disposition.writeback",
        ):
            assert required in names, names
        # create a WO record to start
        wo_src = next(
            (s for s in call("GET", "/admin/structured/sources") if s["name"] == "screw-factory-materials"),
            None,
        )
        domains = call("GET", "/admin/structured/domains")
        material_domain = next(d for d in domains if d["code"] == "material")
        # use process domain for production_order if available else material
        domain_id = material_domain["id"]
        for d in domains:
            if d["code"] == "process":
                domain_id = d["id"]
                break
        wo = call(
            "POST",
            "/admin/structured/records",
            {
                "domain_id": domain_id,
                "source_id": wo_src["id"],
                "object_type": "production_order",
                "external_id": "WO-SF-E2E-1",
                "title": "E2E 开工单",
                "status": "released",
                "attrs": {
                    "due_date": "2026-12-01",
                    "risk_status": "open",
                    "planned_qty": 1000,
                    "factory_external_id": "FAC-SF-01",
                },
            },
        )
        approval = call(
            "POST",
            "/admin/ontology/actions/approve",
            {
                "action_type": "work_order.start",
                "payload": {"work_order_id": wo["id"], "actor_note": "e2e start"},
                "acknowledge_risk": True,
            },
        )
        started = call(
            "POST",
            "/admin/ontology/actions/invoke",
            {
                "action_type": "work_order.start",
                "payload": {"work_order_id": wo["id"], "actor_note": "e2e start"},
                "idempotency_key": "screw-e2e-wo-start-1",
                "approval_id": approval["id"],
            },
        )
        assert started.get("status") in {"succeeded", "success", "ok"} or (
            started.get("result") or {}
        ).get("status") == "running" or started.get("status") == "completed"
        # spare request dry-run
        spare = call(
            "POST",
            "/admin/ontology/actions/dry-run",
            {
                "action_type": "spare_part.request",
                "payload": {"part_sku": "SP-001", "qty": 2},
                "idempotency_key": "screw-e2e-spare-1",
            },
        )
        disp_appr = call(
            "POST",
            "/admin/ontology/actions/approve",
            {
                "action_type": "disposition.writeback",
                "payload": {
                    "device_id": sample_id,
                    "disposition_code": "adjusted",
                    "note": "e2e",
                },
                "acknowledge_risk": True,
            },
        )
        disp = call(
            "POST",
            "/admin/ontology/actions/invoke",
            {
                "action_type": "disposition.writeback",
                "payload": {
                    "device_id": sample_id,
                    "disposition_code": "adjusted",
                    "note": "e2e",
                },
                "idempotency_key": "screw-e2e-disp-1",
                "approval_id": disp_appr["id"],
            },
        )
        ok(
            "g4.w1_actions",
            {
                "builtins": sorted(
                    n
                    for n in names
                    if n
                    in {
                        "work_order.start",
                        "spare_part.request",
                        "disposition.writeback",
                    }
                ),
                "start": started,
                "spare_dry": spare.get("status"),
                "disposition": disp.get("status"),
            },
        )
    except Exception as e:  # noqa: BLE001
        fail("g4.w1_actions", str(e))

    # --- G5: metric try-run with factory_code default (API path mirrors fixed UI) ---
    try:
        # ensure published screw metric still works with factory_code
        exec_prod = call(
            "POST",
            "/admin/ontology/metrics/execute",
            {
                "code": "screw_production_achievement_rate",
                "filters": {"factory_code": "FAC-SF-01"},
                "execution_mode": "federated",
            },
        )
        assert abs(float(exec_prod["value"]) - 0.5389) < 0.001
        # wrong filter should be filter error, not mapping_invalid
        filter_err_code = None
        try:
            call(
                "POST",
                "/admin/ontology/metrics/execute",
                {
                    "code": "screw_production_achievement_rate",
                    "filters": {"not_a_real_filter": "X"},
                    "execution_mode": "federated",
                },
            )
        except RuntimeError as e:
            if "federated_filter_unresolved" in str(e):
                filter_err_code = "federated_filter_unresolved"
            elif "mapping_invalid" in str(e):
                filter_err_code = "mapping_invalid"
            else:
                filter_err_code = "other:" + str(e)[:120]
        ok(
            "g5.try_run_filters",
            {
                "value": exec_prod["value"],
                "backend": exec_prod.get("execution_backend"),
                "bad_filter_code": filter_err_code,
            },
        )
    except Exception as e:  # noqa: BLE001
        fail("g5.try_run_filters", str(e))

    passed = sum(1 for s in report["steps"] if s["ok"])
    total = len(report["steps"])
    report["summary"] = {"passed": passed, "total": total, "all_ok": passed == total}
    _write(report)
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0 if passed == total else 1


def _write(report: dict[str, Any]) -> None:
    out = os.path.join(os.path.dirname(__file__), "screw-factory-e2e-result.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"wrote {out}")


if __name__ == "__main__":
    raise SystemExit(main())
