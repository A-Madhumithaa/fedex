"""Pure-Python Professional PDF Report Generator.

Produces standards-compliant, multi-page PDF documents with zero external native
dependencies — guaranteed to work cleanly on Windows, macOS, and Linux.
"""

from pathlib import Path
import textwrap
import uuid
from datetime import datetime, timezone
from config import settings
from database.connection import get_db


def _pdf_escape(text: str) -> str:
    safe = (text or "").encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _SimplePdfBuilder:
    PAGE_W = 612
    PAGE_H = 792
    MARGIN = 46

    def __init__(self, title: str, subtitle: str) -> None:
        self.title = title
        self.subtitle = subtitle
        self.pages: list[list[str]] = []
        self.y = 0
        self._new_page(first=True)

    def _new_page(self, first: bool = False) -> None:
        cmds: list[str] = []
        # Deep navy header accent bar
        if first:
            cmds.append("0.04 0.08 0.18 rg 0 705 612 87 re f")
            cmds.append("0.13 0.83 0.93 rg 0 702 612 3 re f")
            cmds.append("1 1 1 rg")
            cmds.append(f"BT /F2 20 Tf {self.MARGIN} 752 Td ({_pdf_escape('NEXORA AI')}) Tj ET")
            cmds.append("0.55 0.88 0.98 rg")
            cmds.append(f"BT /F1 10 Tf {self.MARGIN} 734 Td ({_pdf_escape(self.title)}) Tj ET")
            cmds.append("0.75 0.82 0.92 rg")
            cmds.append(f"BT /F1 8 Tf {self.MARGIN} 718 Td ({_pdf_escape(self.subtitle)}) Tj ET")
            self.y = 678
        else:
            cmds.append("0.04 0.08 0.18 rg 0 758 612 34 re f")
            cmds.append("0.13 0.83 0.93 rg 0 756 612 2 re f")
            cmds.append("0.85 0.92 1 rg")
            cmds.append(f"BT /F2 9 Tf {self.MARGIN} 770 Td ({_pdf_escape('NEXORA AI - Investigation Report (cont.)')}) Tj ET")
            self.y = 732
        self.pages.append(cmds)

    def _ensure_space(self, needed: int = 24) -> None:
        if self.y - needed < 52:
            self._new_page(first=False)

    def add_section(self, heading: str) -> None:
        self._ensure_space(36)
        self.y -= 8
        cmds = self.pages[-1]
        cmds.append(f"0.93 0.96 1.0 rg {self.MARGIN - 6} {self.y - 4} {self.PAGE_W - self.MARGIN * 2 + 12} 18 re f")
        cmds.append(f"0.13 0.55 0.88 rg {self.MARGIN - 6} {self.y - 4} 3 18 re f")
        cmds.append("0.05 0.14 0.30 rg")
        cmds.append(f"BT /F2 10.5 Tf {self.MARGIN + 2} {self.y + 1} Td ({_pdf_escape(heading)}) Tj ET")
        self.y -= 22

    def add_kv(self, label: str, value: str) -> None:
        wrapped = textwrap.wrap(str(value or "N/A"), width=78) or ["N/A"]
        for i, line in enumerate(wrapped):
            self._ensure_space(14)
            cmds = self.pages[-1]
            if i == 0:
                cmds.append("0.20 0.28 0.40 rg")
                cmds.append(f"BT /F2 8.5 Tf {self.MARGIN} {self.y} Td ({_pdf_escape(label + ':')}) Tj ET")
            cmds.append("0.12 0.16 0.23 rg")
            cmds.append(f"BT /F1 8.5 Tf {self.MARGIN + 135} {self.y} Td ({_pdf_escape(line)}) Tj ET")
            self.y -= 13

    def add_paragraph(self, text: str, bullet: bool = False, indent: int = 0) -> None:
        prefix = "- " if bullet else ""
        max_w = max(50, 96 - indent // 5)
        lines = []
        for raw_line in str(text or "").splitlines() or [""]:
            if not raw_line.strip():
                lines.append("")
            else:
                lines.extend(textwrap.wrap(prefix + raw_line, width=max_w))
                prefix = "  " if bullet else ""
        for line in lines:
            self._ensure_space(13)
            self.pages[-1].append("0.14 0.19 0.27 rg")
            self.pages[-1].append(f"BT /F1 8.5 Tf {self.MARGIN + indent} {self.y} Td ({_pdf_escape(line)}) Tj ET")
            self.y -= 12.2

    def build_bytes(self) -> bytes:
        objects: list[bytes] = []
        # 1: Catalog, 2: Pages, 3: Font F1, 4: Font F2
        total_pages = len(self.pages)
        page_obj_nums = []
        content_obj_nums = []

        next_id = 5
        for _ in range(total_pages):
            page_obj_nums.append(next_id)
            content_obj_nums.append(next_id + 1)
            next_id += 2

        objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
        kids = " ".join(f"{n} 0 R" for n in page_obj_nums)
        objects.append(f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {total_pages} >> endobj\n".encode("latin-1"))
        objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")
        objects.append(b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n")

        for idx, cmds in enumerate(self.pages):
            # Footer
            footer = f"NEXORA AI Read-Only Incident Intelligence | Page {idx + 1} of {total_pages}"
            cmds.append("0.45 0.52 0.62 rg")
            cmds.append(f"BT /F1 7.5 Tf {self.MARGIN} 26 Td ({_pdf_escape(footer)}) Tj ET")
            stream = "\n".join(cmds).encode("latin-1", "replace")
            p_num = page_obj_nums[idx]
            c_num = content_obj_nums[idx]
            objects.append(
                f"{p_num} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.PAGE_W} {self.PAGE_H}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {c_num} 0 R >> endobj\n".encode("latin-1")
            )
            objects.append(
                f"{c_num} 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n"
            )

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
        out.extend(
            f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
        )
        return bytes(out)


def generate_incident_pdf_report(bundle: dict) -> dict:
    app = bundle["application"]
    inc = bundle["incident"]
    session = bundle.get("session")
    tasks = bundle.get("agent_tasks", [])
    findings = bundle.get("agent_findings", [])
    hypotheses = bundle.get("hypotheses", [])
    evidence = bundle.get("evidence", [])
    recommendations = bundle.get("recommendations", [])
    verification = bundle.get("verification")

    demo_tag = "" if inc.get("is_demo") else " [VERIFIED RECORD]"
    pdf = _SimplePdfBuilder(
        title=f"Incident Report: {inc['id']} - {inc['title'][:65]}{demo_tag}",
        subtitle=f"Application: {app['name']} ({app['id']}) | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | READ-ONLY ADVISORY REPORT",
    )

    pdf.add_section("1. Application & Incident Overview")
    pdf.add_kv("Application", f"{app['name']} ({app['id']})")
    pdf.add_kv("Stack", f"{app.get('primary_language', 'Unknown')} / {app.get('framework', 'Unknown')}")
    pdf.add_kv("Incident ID", inc["id"])
    pdf.add_kv("Severity / Status", f"{inc['severity'].upper()} / {inc['status'].upper()}")
    pdf.add_kv("Category", inc["category"])
    pdf.add_kv("Affected Component", inc["affected_component"])
    pdf.add_kv("Detected At", inc["detected_at"])
    pdf.add_kv("Triage Verdict", (inc.get("triage_verdict") or "pending_review").replace("_", " ").upper())
    if inc.get("triage_reason"):
        pdf.add_kv("Triage Reason", inc["triage_reason"])
    pdf.add_kv("Approval Package", (inc.get("approval_status") or "pending_review").replace("_", " ").upper())
    if inc.get("approval_reviewer"):
        pdf.add_kv("Reviewer Decision", f"{inc['approval_reviewer']} - {inc.get('approval_note') or 'No comment'}")
    pdf.add_kv("Data Origin", "Workspace Snapshot" if inc.get("is_demo") else "Connected Application Data")

    pdf.add_section("2. Problem Description")
    pdf.add_paragraph(inc.get("description", ""))
    if inc.get("plain_explanation"):
        pdf.add_paragraph("Plain-English summary: " + inc["plain_explanation"])

    pdf.add_section("3. Multi-Agent Investigation Workflow & Findings")
    if tasks:
        for t in tasks:
            pdf.add_paragraph(f"{t['agent_name']} [{t['status'].upper()}] - {t['current_task']}", bullet=True)
    else:
        pdf.add_paragraph("No multi-agent investigation tasks recorded yet.")
    if findings:
        pdf.add_paragraph("")
        for f in findings:
            pdf.add_paragraph(
                f"{f['agent_name']} ({f['finding_classification'].replace('_', ' ')}): {f['title']} - {f['finding_text']} (conf: {round(f['confidence']*100)}%)",
                bullet=True,
            )

    pdf.add_section("4. Root Cause Analysis")
    if hypotheses:
        for h in hypotheses:
            tag = "PRIMARY" if h.get("is_primary") else f"ALT #{h.get('rank')}"
            pdf.add_paragraph(f"[{tag}] {h['title']} ({round(h['confidence_score']*100)}% confidence)", bullet=True)
            pdf.add_paragraph(h.get("explanation", ""), indent=14)
    else:
        pdf.add_paragraph("No root cause hypotheses generated yet.")

    pdf.add_section("5. Supporting Evidence Ledger")
    if evidence:
        for e in evidence[:15]:
            pdf.add_paragraph(
                f"{e['id']} [{e['verification_status'].upper()}] ({e['source_system']}) - {e['description']}",
                bullet=True,
            )
    else:
        pdf.add_paragraph("No evidence records attached.")

    pdf.add_section("6. Verification & Confidence Explanation")
    if verification:
        pdf.add_kv("Overall Status", verification["overall_status"].replace("_", " ").upper())
        pdf.add_kv("Confidence Score", f"{round(verification['confidence_score'] * 100)}%")
        missing = verification.get("missing_evidence") or []
        if missing:
            pdf.add_paragraph("Remaining Uncertainties / Missing Evidence:")
            for m in missing:
                pdf.add_paragraph(m, bullet=True, indent=10)
    else:
        pdf.add_paragraph("Verification has not yet been executed for this incident.")

    pdf.add_section("7. Advisory Recommendations (Human Review Required - Not Implemented)")
    if recommendations:
        for r in recommendations:
            pdf.add_paragraph(
                f"[{r['priority'].upper()} | check: {r['verification_status'].upper()}] {r['title']} - {r['rationale']}",
                bullet=True,
            )
            pdf.add_paragraph(f"Expected impact: {r['expected_impact']} | Risk: {r['risk_level']} | Implemented: NO", indent=14)
            if r.get("validation_approach"):
                pdf.add_paragraph(f"Validation: {r['validation_approach']}", indent=14)
            if r.get("rollback_considerations"):
                pdf.add_paragraph(f"Rollback: {r['rollback_considerations']}", indent=14)
    else:
        pdf.add_paragraph("No recommendations available yet.")

    pdf_bytes = pdf.build_bytes()
    report_id = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    file_name = f"NEXORA_{inc['id']}_{report_id}.pdf"
    file_path = settings.REPORTS_DIR / file_name
    file_path.write_bytes(pdf_bytes)
    now = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        conn.execute(
            """INSERT INTO generated_reports
               (id, application_id, incident_id, session_id, title, file_name, file_path, is_demo, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                report_id,
                app["id"],
                inc["id"],
                session["id"] if session else None,
                f"{inc['id']} - {inc['title']}",
                file_name,
                str(file_path),
                int(bool(inc.get("is_demo"))),
                now,
            ),
        )
    return {
        "id": report_id,
        "application_id": app["id"],
        "incident_id": inc["id"],
        "title": f"{inc['id']} - {inc['title']}",
        "file_name": file_name,
        "download_url": f"/api/reports/{report_id}/download",
        "size_bytes": len(pdf_bytes),
        "is_demo": bool(inc.get("is_demo")),
        "created_at": now,
    }
