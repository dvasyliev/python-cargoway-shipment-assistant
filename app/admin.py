"""The staff pages: the refund approval queue and the pilot dashboard."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app import db, metrics, payments

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


def require_staff(request: Request) -> dict:
    """Only staff pass. The role is read from the database on every request, never from the cookie."""
    email = request.session.get("email")
    if not email:
        raise HTTPException(401, "Sign in first")
    with db.connect() as conn:
        row = conn.execute("SELECT role FROM customers WHERE email = %s", (email,)).fetchone()
    if row is None or row[0] != "staff":
        raise HTTPException(403, "Staff only")
    return {"email": email}


@router.get("/approvals")
def approvals_page(request: Request, staff: dict = Depends(require_staff)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, customer_id, shipment_number, amount_cents, status FROM approvals "
            "WHERE status IN ('confirmed', 'approved') ORDER BY created_at"
        ).fetchall()
    approvals = [
        {"id": str(r[0]), "customer_id": r[1], "shipment_number": r[2], "amount_cents": r[3], "status": r[4]} for r in rows
    ]
    return templates.TemplateResponse(request, "approvals.html", {"approvals": approvals, "staff": staff})


@router.post("/approvals/{approval_id}/approve")
def approve(approval_id: str, staff: dict = Depends(require_staff)):
    with db.connect() as conn:
        row = conn.execute(
            "UPDATE approvals SET status = 'approved', decided_at = now() "
            "WHERE id = %s AND status IN ('confirmed', 'approved') RETURNING customer_id, amount_cents",
            (approval_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(409, "This refund cannot be approved")
    payments.create_refund(approval_id, row[0], row[1])  # the approval id is the idempotency key
    with db.connect() as conn:
        conn.execute("UPDATE approvals SET status = 'paid' WHERE id = %s", (approval_id,))
    return RedirectResponse("/admin/approvals", status_code=303)


@router.post("/approvals/{approval_id}/reject")
def reject(approval_id: str, staff: dict = Depends(require_staff)):
    with db.connect() as conn:
        row = conn.execute(
            "UPDATE approvals SET status = 'rejected', decided_at = now() WHERE id = %s AND status = 'confirmed' RETURNING id",
            (approval_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(409, "This refund cannot be rejected")
    return RedirectResponse("/admin/approvals", status_code=303)


@router.get("/dashboard")
def dashboard_page(request: Request, staff: dict = Depends(require_staff)):
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "week": metrics.load(7),
            "baseline": metrics.BASELINE,
            "staff": staff,
        },
    )
