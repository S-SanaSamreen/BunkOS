"""Station domain API routers for Phase 1."""
import uuid
from datetime import datetime, timezone
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.station.models import ReadingType, MaintenanceStatus, StationAuditStatus, AuditFindingCategory, MaintenanceType
from app.domains.station.schemas import (
    DispenserCreate, DispenserResponse,
    NozzleCreate, NozzleResponse,
    StorageTankCreate, StorageTankResponse,
    StationPriceCreate, StationPriceResponse,
    ShiftCreate, ShiftResponse,
    MeterReadingCreate, MeterReadingResponse,
    ReadingCorrectionCreate, ReadingCorrectionResponse,
    ShiftCloseRequest, ShiftSalesResponse,
    FuelReceiptCreate, FuelReceiptResponse,
    CreditCustomerCreate, CreditCustomerResponse,
    CreditTransactionCreate, CreditTransactionResponse,
    CreditPaymentCreate, CreditPaymentResponse,
    ComplianceItemCreate, ComplianceItemResponse,
    MaintenanceRequestCreate, MaintenanceRequestResponse,
    StationAuditCreate, StationAuditResponse,
    AuditFindingCreate, AuditFindingResponse,
)
from app.domains.station.services import (
    StationAssetService, ShiftService, FuelReceiptService,
    CreditService, ComplianceService, MaintenanceService, StationAuditService,
    StationError,
)

router = APIRouter(prefix="/stations/{node_id}", tags=["Station"])

_asset_svc = StationAssetService()
_shift_svc = ShiftService()
_receipt_svc = FuelReceiptService()
_credit_svc = CreditService()
_compliance_svc = ComplianceService()
_maint_svc = MaintenanceService()
_audit_svc = StationAuditService()


def _station_error(e: StationError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


# ── Assets ───────────────────────────────────────────────────────────────────

@router.post("/dispensers", response_model=DispenserResponse, status_code=201)
async def create_dispenser(node_id: uuid.UUID, body: DispenserCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:config:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _asset_svc.create_dispenser(session, ctx.tenant_id, node_id, body.code, body.label)
        except StationError as e:
            _station_error(e)


@router.get("/dispensers", response_model=List[DispenserResponse])
async def list_dispensers(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:config:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _asset_svc.list_dispensers(session, ctx.tenant_id, node_id)


@router.post("/dispensers/{dispenser_id}/nozzles", response_model=NozzleResponse, status_code=201)
async def create_nozzle(node_id: uuid.UUID, dispenser_id: uuid.UUID, body: NozzleCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:config:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _asset_svc.create_nozzle(session, ctx.tenant_id, dispenser_id, body.product_id, body.code, body.label, body.meter_rollover_limit)
        except StationError as e:
            _station_error(e)


@router.post("/tanks", response_model=StorageTankResponse, status_code=201)
async def create_tank(node_id: uuid.UUID, body: StorageTankCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:config:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _asset_svc.create_tank(session, ctx.tenant_id, node_id, body.product_id, body.code, body.label, body.capacity_litres)
        except StationError as e:
            _station_error(e)


@router.get("/tanks", response_model=List[StorageTankResponse])
async def list_tanks(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:config:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _asset_svc.list_tanks(session, ctx.tenant_id, node_id)


@router.post("/prices", response_model=StationPriceResponse, status_code=201)
async def set_price(node_id: uuid.UUID, body: StationPriceCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:price:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _asset_svc.set_price(session, ctx.tenant_id, node_id, body.product_id, body.selling_price, body.effective_from, body.grade_id, ctx.user_id)
        except StationError as e:
            _station_error(e)


# ── Shifts ───────────────────────────────────────────────────────────────────

@router.post("/shifts", response_model=ShiftResponse, status_code=201)
async def open_shift(node_id: uuid.UUID, body: ShiftCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("shift:open"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _shift_svc.open_shift(session, ctx.tenant_id, node_id, body.shift_number, body.assigned_to, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.get("/shifts", response_model=List[ShiftResponse])
async def list_shifts(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("shift:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _shift_svc.list_shifts(session, ctx.tenant_id, node_id)


@router.post("/shifts/{shift_id}/readings", response_model=MeterReadingResponse, status_code=201)
async def record_reading(node_id: uuid.UUID, shift_id: uuid.UUID, body: MeterReadingCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:shift:enter"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _shift_svc.record_reading(session, ctx.tenant_id, shift_id, body.nozzle_id, body.reading_type, body.reading_value, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.post("/shifts/{shift_id}/readings/{reading_id}/correct", response_model=ReadingCorrectionResponse, status_code=201)
async def correct_reading(node_id: uuid.UUID, shift_id: uuid.UUID, reading_id: uuid.UUID, body: ReadingCorrectionCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("shift:verify"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _shift_svc.correct_reading(session, ctx.tenant_id, reading_id, body.corrected_value, body.reason, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.post("/shifts/{shift_id}/close", response_model=ShiftSalesResponse)
async def close_shift(node_id: uuid.UUID, shift_id: uuid.UUID, body: ShiftCloseRequest, ctx: Annotated[TupleSessionContext, Depends(require_permission("shift:submit"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            pb = [{"payment_method": p.payment_method, "amount": p.amount} for p in body.payment_breakdown]
            return await _shift_svc.close_shift(session, ctx.tenant_id, shift_id, body.actual_cash, pb, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.post("/shifts/{shift_id}/verify", response_model=ShiftResponse)
async def verify_shift(node_id: uuid.UUID, shift_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("shift:verify"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _shift_svc.verify_shift(session, ctx.tenant_id, shift_id, ctx.user_id)
        except StationError as e:
            _station_error(e)


# ── Fuel Receipts ─────────────────────────────────────────────────────────────

@router.post("/receipts", response_model=FuelReceiptResponse, status_code=201)
async def create_receipt(node_id: uuid.UUID, body: FuelReceiptCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:receipt:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _receipt_svc.create(session, ctx.tenant_id, node_id, product_id=body.product_id, receiving_tank_id=body.receiving_tank_id, receipt_number=body.receipt_number, supplier_name=body.supplier_name, tanker_number=body.tanker_number, ordered_qty=body.ordered_qty, delivered_qty=body.delivered_qty, received_qty=body.received_qty, uom_code=body.uom_code, receipt_date=body.receipt_date, received_by=ctx.user_id,
                indent_id=body.indent_id,
                loading_id=body.loading_id,
            )
        except StationError as e:
            _station_error(e)


@router.get("/receipts", response_model=List[FuelReceiptResponse])
async def list_receipts(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:receipt:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _receipt_svc.list(session, ctx.tenant_id, node_id)


@router.post("/receipts/{receipt_id}/verify", response_model=FuelReceiptResponse)
async def verify_receipt(node_id: uuid.UUID, receipt_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:receipt:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _receipt_svc.verify(session, ctx.tenant_id, receipt_id, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.post("/receipts/{receipt_id}/finalize", response_model=FuelReceiptResponse)
async def finalize_receipt(node_id: uuid.UUID, receipt_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:receipt:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _receipt_svc.finalize(session, ctx.tenant_id, receipt_id, ctx.user_id)
        except StationError as e:
            _station_error(e)


# ── Credit ────────────────────────────────────────────────────────────────────

@router.post("/credit/customers", response_model=CreditCustomerResponse, status_code=201)
async def create_credit_customer(node_id: uuid.UUID, body: CreditCustomerCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:credit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            customer = await _credit_svc.create_customer(session, ctx.tenant_id, node_id, body.name, body.account_code, body.credit_limit)
            utilisation = await _credit_svc.get_utilisation(session, ctx.tenant_id, customer.id)
            data = {**customer.__dict__, "current_utilisation": utilisation}
            return CreditCustomerResponse.model_validate(data)
        except StationError as e:
            _station_error(e)


@router.get("/credit/customers", response_model=List[CreditCustomerResponse])
async def list_credit_customers(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:credit:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        customers = await _credit_svc.list_customers(session, ctx.tenant_id, node_id)
        result = []
        for c in customers:
            util = await _credit_svc.get_utilisation(session, ctx.tenant_id, c.id)
            result.append(CreditCustomerResponse.model_validate({**c.__dict__, "current_utilisation": util}))
        return result


@router.post("/credit/customers/{customer_id}/transactions", response_model=CreditTransactionResponse, status_code=201)
async def add_credit_transaction(node_id: uuid.UUID, customer_id: uuid.UUID, body: CreditTransactionCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:credit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _credit_svc.add_transaction(session, ctx.tenant_id, customer_id, body.amount, body.volume_litres, body.shift_id, body.description, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.post("/credit/customers/{customer_id}/payments", response_model=CreditPaymentResponse, status_code=201)
async def record_credit_payment(node_id: uuid.UUID, customer_id: uuid.UUID, body: CreditPaymentCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:credit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _credit_svc.record_payment(session, ctx.tenant_id, customer_id, body.amount, body.payment_method, body.reference, ctx.user_id)
        except StationError as e:
            _station_error(e)


# ── Compliance ────────────────────────────────────────────────────────────────

@router.post("/compliance", response_model=ComplianceItemResponse, status_code=201)
async def create_compliance_item(node_id: uuid.UUID, body: ComplianceItemCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:compliance:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _compliance_svc.create(session, ctx.tenant_id, node_id, body.item_type, body.authority, body.expiry_date, body.alert_days, reference_number=body.reference_number, issue_date=body.issue_date, document_id=body.document_id)
        except StationError as e:
            _station_error(e)


@router.get("/compliance", response_model=List[ComplianceItemResponse])
async def list_compliance(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:compliance:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _compliance_svc.list(session, ctx.tenant_id, node_id)


@router.get("/compliance/expiring", response_model=List[ComplianceItemResponse])
async def expiring_compliance(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:compliance:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _compliance_svc.get_expiring_soon(session, ctx.tenant_id, node_id)


# ── Maintenance ───────────────────────────────────────────────────────────────

@router.post("/maintenance", response_model=MaintenanceRequestResponse, status_code=201)
async def create_maintenance(node_id: uuid.UUID, body: MaintenanceRequestCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:maintenance:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _maint_svc.create(session, ctx.tenant_id, node_id, body.request_number, body.maintenance_type, body.asset_type, body.description, ctx.user_id, asset_id=body.asset_id, vendor=body.vendor, estimated_cost=body.estimated_cost)
        except StationError as e:
            _station_error(e)


@router.get("/maintenance", response_model=List[MaintenanceRequestResponse])
async def list_maintenance(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:maintenance:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _maint_svc.list(session, ctx.tenant_id, node_id)


@router.patch("/maintenance/{request_id}/status", response_model=MaintenanceRequestResponse)
async def update_maintenance_status(node_id: uuid.UUID, request_id: uuid.UUID, new_status: MaintenanceStatus, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:maintenance:manage"))], actual_cost: float = None):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            from decimal import Decimal
            cost = Decimal(str(actual_cost)) if actual_cost is not None else None
            return await _maint_svc.update_status(session, ctx.tenant_id, request_id, new_status, ctx.user_id, cost)
        except StationError as e:
            _station_error(e)


# ── Station Audit ─────────────────────────────────────────────────────────────

@router.post("/audits", response_model=StationAuditResponse, status_code=201)
async def create_station_audit(node_id: uuid.UUID, body: StationAuditCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:audit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _audit_svc.create(session, ctx.tenant_id, node_id, body.audit_number, body.audit_date, ctx.user_id)
        except StationError as e:
            _station_error(e)


@router.get("/audits", response_model=List[StationAuditResponse])
async def list_station_audits(node_id: uuid.UUID, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:audit:view"))]):
    async with tenant_session(ctx.tenant_id) as session:
        return await _audit_svc.list(session, ctx.tenant_id, node_id)


@router.post("/audits/{audit_id}/findings", response_model=AuditFindingResponse, status_code=201)
async def add_finding(node_id: uuid.UUID, audit_id: uuid.UUID, body: AuditFindingCreate, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:audit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _audit_svc.add_finding(session, ctx.tenant_id, audit_id, body.category, body.description, body.system_value, body.observed_value, body.evidence, body.corrective_action)
        except StationError as e:
            _station_error(e)


@router.patch("/audits/{audit_id}/status", response_model=StationAuditResponse)
async def update_audit_status(node_id: uuid.UUID, audit_id: uuid.UUID, new_status: StationAuditStatus, ctx: Annotated[TupleSessionContext, Depends(require_permission("station:audit:manage"))]):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _audit_svc.update_status(session, ctx.tenant_id, audit_id, new_status, ctx.user_id)
        except StationError as e:
            _station_error(e)
