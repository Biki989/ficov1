"""FICO database models.

Normalised schema covering the entity list in the project mandate (§14).
Portable across SQLite (dev/test) and PostgreSQL (production): geometry is
stored as latitude/longitude floats plus a GeoJSON geometry JSON column, and
UUIDs are stored as 36-char strings. UTC timestamps everywhere. Weights are
canonical kilograms; areas hectares; money is out of scope.
"""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index,
    Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def uid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False)


def pk() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=uid)


# ---------------------------------------------------------------- enumerations

class UserRole(str, PyEnum):
    super_admin = "super_admin"
    state_admin = "state_admin"
    district_officer = "district_officer"
    field_surveyor = "field_surveyor"
    verification_officer = "verification_officer"
    statistician = "statistician"
    researcher = "researcher"
    farmer = "farmer"
    public_visitor = "public_visitor"


class ResourceKind(str, PyEnum):
    pond = "pond"
    tank = "tank"


class ResourceStatus(str, PyEnum):
    draft = "draft"
    registered = "registered"
    verified = "verified"
    archived = "archived"


class FarmingIntensity(str, PyEnum):
    extensive = "extensive"
    semi_intensive = "semi_intensive"
    intensive = "intensive"


class WaterSource(str, PyEnum):
    rainfall = "rainfall"
    groundwater = "groundwater"
    canal = "canal"
    river = "river"
    mixed = "mixed"


class OwnershipCategory(str, PyEnum):
    private_individual = "private_individual"
    community = "community"
    government = "government"


class HarvestEventType(str, PyEnum):
    partial = "partial"
    complete = "complete"


class MeasurementMethod(str, PyEnum):
    measured_scale = "measured_scale"
    farmer_reported = "farmer_reported"
    surveyor_observed = "surveyor_observed"
    sample_weighing = "sample_weighing"


class Disposition(str, PyEnum):
    farm_gate_sale = "farm_gate_sale"
    market_sale = "market_sale"
    household_consumption = "household_consumption"
    gift = "gift"
    seed_retention = "seed_retention"
    other = "other"


class VisitStatus(str, PyEnum):
    assigned = "assigned"
    in_progress = "in_progress"
    submitted = "submitted"
    approved = "approved"
    nonresponse = "nonresponse"
    cancelled = "cancelled"


class ResponseStatus(str, PyEnum):
    draft = "draft"
    submitted = "submitted"
    under_review = "under_review"
    approved = "approved"
    rejected = "rejected"


class VerificationTaskKind(str, PyEnum):
    duplicate_check = "duplicate_check"
    outlier = "outlier"
    missing_measurement = "missing_measurement"
    gps_inconsistency = "gps_inconsistency"
    incomplete_survey = "incomplete_survey"
    random_verification = "random_verification"
    sample_weighing = "sample_weighing"


class VerificationStatus(str, PyEnum):
    open = "open"
    clarified = "clarified"
    approved = "approved"
    rejected = "rejected"
    reopened = "reopened"


class RunStatus(str, PyEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class PublicationStatus(str, PyEnum):
    draft = "draft"
    review = "review"
    approved = "approved"
    published = "published"
    withdrawn = "withdrawn"


class JobStatus(str, PyEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class ResourceAction(str, PyEnum):
    create = "create"
    update = "update"
    archive = "archive"
    verify = "verify"


# ------------------------------------------------------------------ identity

class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict)


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    district_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("regions.id"))
    language: Mapped[str] = mapped_column(String(8), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret: Mapped[str | None] = mapped_column(String(64))  # provisioning secret
    invited_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    password_reset_token: Mapped[str | None] = mapped_column(String(64), index=True)
    password_reset_expires: Mapped[datetime | None] = mapped_column(DateTime)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)
    district = relationship("Region")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)


class Session(TimestampMixin, Base):
    __tablename__ = "sessions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(128), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    user_agent: Mapped[str | None] = mapped_column(String(300))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = pk()
    actor_id: Mapped[str | None] = mapped_column(String(36), index=True)
    actor_role: Mapped[str | None] = mapped_column(String(40))
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(36), index=True)
    detail_json: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


# ------------------------------------------------------------------- geography

class Region(TimestampMixin, Base):
    """Administrative regions: level in {state, district, block, village}."""
    __tablename__ = "regions"
    id: Mapped[str] = pk()
    level: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("regions.id"))
    boundary_geojson: Mapped[dict | None] = mapped_column(JSON)
    centroid_lat: Mapped[float | None] = mapped_column(Float)
    centroid_lon: Mapped[float | None] = mapped_column(Float)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# --------------------------------------------------------- farmers and farms

class FarmerProfile(TimestampMixin, Base):
    __tablename__ = "farmer_profiles"
    id: Mapped[str] = pk()
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    village_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("regions.id"))
    district_id: Mapped[str] = mapped_column(String(36), ForeignKey("regions.id"), index=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes: Mapped[str | None] = mapped_column(Text)


class Farm(TimestampMixin, Base):
    __tablename__ = "farms"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    farmer_id: Mapped[str] = mapped_column(String(36), ForeignKey("farmer_profiles.id"), index=True)
    district_id: Mapped[str] = mapped_column(String(36), ForeignKey("regions.id"), index=True)


# ------------------------------------------------------- resource frame core

class Resource(TimestampMixin, Base):
    """A pond or tank (the sampling unit)."""
    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_lat"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_lon"),
        CheckConstraint("surface_area_ha > 0", name="ck_area"),
        Index("ix_resources_district_status", "district_id", "status"),
    )
    id: Mapped[str] = pk()
    resource_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # pond | tank
    status: Mapped[str] = mapped_column(String(12), default=ResourceStatus.registered.value,
                                        nullable=False, index=True)
    farm_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("farms.id"), index=True)
    farmer_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("farmer_profiles.id"))
    district_id: Mapped[str] = mapped_column(String(36), ForeignKey("regions.id"), index=True)
    block_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("regions.id"))
    village_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("regions.id"))
    name: Mapped[str | None] = mapped_column(String(160))
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    boundary_geojson: Mapped[dict | None] = mapped_column(JSON)
    surface_area_ha: Mapped[float] = mapped_column(Float, nullable=False)
    avg_depth_m: Mapped[float | None] = mapped_column(Float)
    water_source: Mapped[str | None] = mapped_column(String(20))
    ownership: Mapped[str | None] = mapped_column(String(30))
    intensity: Mapped[str | None] = mapped_column(String(20), index=True)
    species_json: Mapped[list] = mapped_column(JSON, default=list)
    stocking_density_per_ha: Mapped[float | None] = mapped_column(Float)
    feed_practice: Mapped[str | None] = mapped_column(String(120))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    photo_urls: Mapped[list] = mapped_column(JSON, default=list)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)

    district = relationship("Region", foreign_keys=[district_id])


class ResourceVersion(TimestampMixin, Base):
    """Immutable snapshot of consequential attributes after each change."""
    __tablename__ = "resource_versions"
    id: Mapped[str] = pk()
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    change_note: Mapped[str | None] = mapped_column(String(300))
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    action: Mapped[str] = mapped_column(String(12), nullable=False)


class ResourceFrame(TimestampMixin, Base):
    """Frozen, versioned list of eligible resources used by a sampling design."""
    __tablename__ = "resource_frames"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="draft", nullable=False)  # draft|frozen
    definition_json: Mapped[dict] = mapped_column(JSON, default=dict)  # eligibility filters
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime)
    frozen_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    frame_hash: Mapped[str | None] = mapped_column(String(64))
    resource_count: Mapped[int] = mapped_column(Integer, default=0)


class FrameMembership(TimestampMixin, Base):
    __tablename__ = "frame_memberships"
    __table_args__ = (UniqueConstraint("frame_id", "resource_id", name="uq_frame_resource"),)
    id: Mapped[str] = pk()
    frame_id: Mapped[str] = mapped_column(String(36), ForeignKey("resource_frames.id"), index=True)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    stratum_label: Mapped[str | None] = mapped_column(String(80), index=True)


# ------------------------------------------------------------ biology records

class Species(TimestampMixin, Base):
    __tablename__ = "species"
    id: Mapped[str] = pk()
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name_english: Mapped[str] = mapped_column(String(120), nullable=False)
    name_assamese: Mapped[str | None] = mapped_column(String(120))
    name_scientific: Mapped[str | None] = mapped_column(String(160))


class StockingEvent(TimestampMixin, Base):
    __tablename__ = "stocking_events"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    species_id: Mapped[str] = mapped_column(String(36), ForeignKey("species.id"))
    stocked_on: Mapped[str] = mapped_column(String(10))  # ISO date
    seed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_seed_weight_g: Mapped[float | None] = mapped_column(Float)
    source_type: Mapped[str | None] = mapped_column(String(40))
    recorded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(String(300))
    is_transfer_in: Mapped[bool] = mapped_column(Boolean, default=False)


class FeedingRecord(TimestampMixin, Base):
    __tablename__ = "feeding_records"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    fed_on: Mapped[str] = mapped_column(String(10))
    feed_type: Mapped[str | None] = mapped_column(String(60))
    feed_quantity_kg: Mapped[float | None] = mapped_column(Float)
    recorded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))


# ------------------------------------------------------------- harvest events

class HarvestEvent(TimestampMixin, Base):
    """One harvest occurrence with species lines and dispositions."""
    __tablename__ = "harvest_events"
    __table_args__ = (
        CheckConstraint("harvest_date != ''", name="ck_harvest_date"),
        Index("ix_harvest_resource_date", "resource_id", "harvest_date"),
    )
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(12), nullable=False)  # partial|complete
    harvest_date: Mapped[str] = mapped_column(String(10), nullable=False)
    measurement_method: Mapped[str] = mapped_column(String(24), nullable=False)
    recorded_by_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    recorded_via: Mapped[str] = mapped_column(String(20), default="farmer")  # farmer|survey|sync
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="submitted", nullable=False)
    total_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_value_inr: Mapped[float | None] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(String(500))
    lines: Mapped[list["HarvestLine"]] = relationship(
        back_populates="event", cascade="all, delete-orphan")


class HarvestLine(TimestampMixin, Base):
    __tablename__ = "harvest_lines"
    id: Mapped[str] = pk()
    event_id: Mapped[str] = mapped_column(String(36), ForeignKey("harvest_events.id"), index=True)
    species_id: Mapped[str] = mapped_column(String(36), ForeignKey("species.id"), nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    avg_length_cm: Mapped[float | None] = mapped_column(Float)
    sample_count: Mapped[int | None] = mapped_column(Integer)
    dispositions: Mapped[list] = mapped_column(JSON, default=list)  # [{disposition, weight_kg, buyer, price_inr_per_kg}]
    event = relationship("HarvestEvent", back_populates="lines")


# ------------------------------------------------------------------- evidence

class EvidenceFile(TimestampMixin, Base):
    __tablename__ = "evidence_files"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    mimetype: Mapped[str] = mapped_column(String(60))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(300))
    uploaded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------- survey / sampling

class SurveyCycle(TimestampMixin, Base):
    __tablename__ = "survey_cycles"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    reporting_period: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g. 2025-26
    period_start: Mapped[str] = mapped_column(String(10))
    period_end: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default="draft", nullable=False)
    frame_id: Mapped[str] = mapped_column(String(36), ForeignKey("resource_frames.id"))
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))


class SamplingDesign(TimestampMixin, Base):
    """Approved designs are immutable; amendments create a new version."""
    __tablename__ = "sampling_designs"
    id: Mapped[str] = pk()
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    supersedes_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sampling_designs.id"))
    cycle_id: Mapped[str] = mapped_column(String(36), ForeignKey("survey_cycles.id"), index=True)
    frame_id: Mapped[str] = mapped_column(String(36), ForeignKey("resource_frames.id"))
    status: Mapped[str] = mapped_column(String(14), default="draft", nullable=False)
    # draft | approved | superseded
    estimator: Mapped[str] = mapped_column(String(30), default="stratified_srswor")
    allocation_method: Mapped[str] = mapped_column(String(20), default="proportional")
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    target_rse_percent: Mapped[float | None] = mapped_column(Float)
    nonresponse_allowance_pct: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_level: Mapped[float] = mapped_column(Float, default=0.95)
    min_per_stratum: Mapped[int] = mapped_column(Integer, default=2)
    rotation_method: Mapped[str | None] = mapped_column(String(30))
    rotation_group_count: Mapped[int | None] = mapped_column(Integer)
    approved_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    design_hash: Mapped[str | None] = mapped_column(String(64))
    selection_algorithm: Mapped[str] = mapped_column(String(60), default="pcg64-srswor-v1")


class DesignStratum(TimestampMixin, Base):
    __tablename__ = "design_strata"
    __table_args__ = (UniqueConstraint("design_id", "label", name="uq_design_stratum"),)
    id: Mapped[str] = pk()
    design_id: Mapped[str] = mapped_column(String(36), ForeignKey("sampling_designs.id"), index=True)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    definition_json: Mapped[dict] = mapped_column(JSON, default=dict)
    population_n: Mapped[int] = mapped_column(Integer, nullable=False)  # N_h
    sample_n: Mapped[int] = mapped_column(Integer, nullable=False)      # n_h (after allowance)
    variance_hint: Mapped[float | None] = mapped_column(Float)          # for Neyman
    is_census: Mapped[bool] = mapped_column(Boolean, default=False)


class SampleSelection(TimestampMixin, Base):
    __tablename__ = "sample_selections"
    __table_args__ = (UniqueConstraint("design_id", "resource_id", name="uq_design_resource"),)
    id: Mapped[str] = pk()
    design_id: Mapped[str] = mapped_column(String(36), ForeignKey("sampling_designs.id"), index=True)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    stratum_label: Mapped[str] = mapped_column(String(80))
    inclusion_probability: Mapped[float] = mapped_column(Float, nullable=False)
    sampling_weight: Mapped[float] = mapped_column(Float, nullable=False)
    rotation_group: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(16), default="in_frame")  # in_frame|replaced|reserve
    reserve_rank: Mapped[int | None] = mapped_column(Integer)


class SurveyAssignment(TimestampMixin, Base):
    """A field visit for a sampled resource in a cycle."""
    __tablename__ = "survey_assignments"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True)
    cycle_id: Mapped[str] = mapped_column(String(36), ForeignKey("survey_cycles.id"), index=True)
    design_id: Mapped[str] = mapped_column(String(36), ForeignKey("sampling_designs.id"))
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    surveyor_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    questionnaire_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("questionnaire_versions.id"))
    status: Mapped[str] = mapped_column(String(14), default=VisitStatus.assigned.value,
                                        nullable=False, index=True)
    scheduled_for: Mapped[str | None] = mapped_column(String(10))
    visited_on: Mapped[str | None] = mapped_column(String(10))
    priority: Mapped[str | None] = mapped_column(String(10))
    nonresponse_reason: Mapped[str | None] = mapped_column(String(200))
    nonresponse_note: Mapped[str | None] = mapped_column(String(500))
    supervisor_note: Mapped[str | None] = mapped_column(String(500))
    gps_lat: Mapped[float | None] = mapped_column(Float)
    gps_lon: Mapped[float | None] = mapped_column(Float)
    gps_accuracy_m: Mapped[float | None] = mapped_column(Float)


class QuestionnaireVersion(TimestampMixin, Base):
    __tablename__ = "questionnaire_versions"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(12), default="published", nullable=False)
    definition_json: Mapped[dict] = mapped_column(JSON, nullable=False)  # sections/questions
    multilingual_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))


class SurveyResponse(TimestampMixin, Base):
    __tablename__ = "survey_responses"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True)
    assignment_id: Mapped[str] = mapped_column(String(36), ForeignKey("survey_assignments.id"),
                                               index=True)
    questionnaire_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("questionnaire_versions.id"))
    surveyor_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(14), default=ResponseStatus.submitted.value,
                                        nullable=False, index=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    answers_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    review_note: Mapped[str | None] = mapped_column(String(400))


class NonresponseRecord(TimestampMixin, Base):
    __tablename__ = "nonresponse_records"
    id: Mapped[str] = pk()
    design_id: Mapped[str] = mapped_column(String(36), ForeignKey("sampling_designs.id"), index=True)
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"))
    assignment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("survey_assignments.id"))
    category: Mapped[str] = mapped_column(String(40), nullable=False)  # refusal|absent|inaccessible|ineligible|other
    note: Mapped[str | None] = mapped_column(String(500))
    recorded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ----------------------------------------------------------------- verification

class VerificationTask(TimestampMixin, Base):
    __tablename__ = "verification_tasks"
    id: Mapped[str] = pk()
    kind: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)  # harvest_event|survey_response|resource
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(400), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default=VerificationStatus.open.value,
                                        nullable=False, index=True)
    assigned_to: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    reviewer_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    resolution_note: Mapped[str | None] = mapped_column(String(500))
    measured_value_json: Mapped[dict | None] = mapped_column(JSON)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


# ----------------------------------------------------------------- environment

class ExternalDataSource(TimestampMixin, Base):
    __tablename__ = "external_data_sources"
    id: Mapped[str] = pk()
    key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)  # weather|satellite|model
    license: Mapped[str | None] = mapped_column(String(200))
    base_url: Mapped[str | None] = mapped_column(String(300))
    requires_credentials: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    spatial_resolution: Mapped[str | None] = mapped_column(String(40))
    temporal_resolution: Mapped[str | None] = mapped_column(String(40))


class EnvironmentalObservation(TimestampMixin, Base):
    __tablename__ = "environmental_observations"
    __table_args__ = (
        Index("ix_env_resource_var_date", "resource_id", "variable", "obs_date"),
        UniqueConstraint("resource_id", "variable", "obs_date", "source_key", "obs_kind",
                         name="uq_env_obs"),
    )
    id: Mapped[str] = pk()
    resource_id: Mapped[str] = mapped_column(String(36), ForeignKey("resources.id"), index=True)
    variable: Mapped[str] = mapped_column(String(40), nullable=False)   # t_mean|rainfall|humidity|wind|elevation|water_coverage|flood_exposure|land_cover
    obs_kind: Mapped[str] = mapped_column(String(16), nullable=False)   # observed|remote_sensed|modelled
    obs_date: Mapped[str] = mapped_column(String(10), nullable=False)
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    source_key: Mapped[str] = mapped_column(String(40), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    quality_flag: Mapped[str | None] = mapped_column(String(20))
    resolution_note: Mapped[str | None] = mapped_column(String(200))


# --------------------------------------------------------- machine learning

class ModelVersion(TimestampMixin, Base):
    __tablename__ = "model_versions"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(60), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    trained_on: Mapped[str] = mapped_column(String(60), nullable=False)  # synthetic_demo
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    params_json: Mapped[dict] = mapped_column(JSON, default=dict)
    artifact_key: Mapped[str | None] = mapped_column(String(300))
    feature_schema_json: Mapped[dict] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=False)


class PredictionRecord(TimestampMixin, Base):
    __tablename__ = "prediction_records"
    id: Mapped[str] = pk()
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("model_versions.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    predicted_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    lower: Mapped[float | None] = mapped_column(Float)
    upper: Mapped[float | None] = mapped_column(Float)
    input_features_json: Mapped[dict] = mapped_column(JSON, default=dict)


# ---------------------------------------------------------------- estimation

class EstimationRun(TimestampMixin, Base):
    """Immutable record of one statistical estimation execution."""
    __tablename__ = "estimation_runs"
    id: Mapped[str] = pk()
    design_id: Mapped[str] = mapped_column(String(36), ForeignKey("sampling_designs.id"), index=True)
    cycle_id: Mapped[str] = mapped_column(String(36), ForeignKey("survey_cycles.id"), index=True)
    domain: Mapped[str] = mapped_column(String(30), default="state")  # state|district:<code>
    status: Mapped[str] = mapped_column(String(12), default=RunStatus.pending.value, nullable=False)
    estimator_id: Mapped[str] = mapped_column(String(40), nullable=False)
    estimator_config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    dataset_hash: Mapped[str | None] = mapped_column(String(64))
    frame_version: Mapped[int | None] = mapped_column(Integer)
    design_version: Mapped[int | None] = mapped_column(Integer)
    code_version: Mapped[str] = mapped_column(String(20), default="")
    random_seed: Mapped[int | None] = mapped_column(Integer)
    assumptions_json: Mapped[dict] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list] = mapped_column(JSON, default=list)
    result_json: Mapped[dict | None] = mapped_column(JSON)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    error: Mapped[str | None] = mapped_column(Text)


class StatisticalResult(TimestampMixin, Base):
    """Disaggregated outputs of an estimation run (state / district / species)."""
    __tablename__ = "statistical_results"
    id: Mapped[str] = pk()
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("estimation_runs.id"), index=True)
    domain_label: Mapped[str] = mapped_column(String(80), nullable=False)  # Assam / district name
    species_code: Mapped[str | None] = mapped_column(String(20))
    period: Mapped[str] = mapped_column(String(20))
    estimate_kg: Mapped[float] = mapped_column(Float, nullable=False)
    variance: Mapped[float | None] = mapped_column(Float)
    standard_error_kg: Mapped[float | None] = mapped_column(Float)
    ci_lower_kg: Mapped[float | None] = mapped_column(Float)
    ci_upper_kg: Mapped[float | None] = mapped_column(Float)
    confidence_level: Mapped[float] = mapped_column(Float, default=0.95)
    rse_percent: Mapped[float | None] = mapped_column(Float)
    sample_n: Mapped[int | None] = mapped_column(Integer)
    population_n: Mapped[int | None] = mapped_column(Integer)
    productivity_kg_per_ha: Mapped[float | None] = mapped_column(Float)
    quality_flags: Mapped[list] = mapped_column(JSON, default=list)


# ------------------------------------------------------- reports / publications

class Report(TimestampMixin, Base):
    __tablename__ = "reports"
    id: Mapped[str] = pk()
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    params_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(12), default="ready")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Publication(TimestampMixin, Base):
    __tablename__ = "publications"
    id: Mapped[str] = pk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("estimation_runs.id"))
    report_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("reports.id"))
    status: Mapped[str] = mapped_column(String(12), default=PublicationStatus.draft.value,
                                        nullable=False, index=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    reviewed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    approved_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    disclosure_note: Mapped[str | None] = mapped_column(String(300))


# ------------------------------------------------------------ platform plumbing

class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None] = mapped_column(DateTime)


class SyncEvent(TimestampMixin, Base):
    """Idempotency ledger for offline submissions from FICO Field."""
    __tablename__ = "sync_events"
    id: Mapped[str] = pk()
    client_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_entity_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(12), default="accepted")
    device_info: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class BackgroundJob(TimestampMixin, Base):
    __tablename__ = "background_jobs"
    id: Mapped[str] = pk()
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(10), default=JobStatus.queued.value,
                                        nullable=False, index=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    run_at: Mapped[datetime | None] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)


class ImportRecord(TimestampMixin, Base):
    __tablename__ = "import_records"
    id: Mapped[str] = pk()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # csv|geojson
    filename: Mapped[str] = mapped_column(String(200))
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    imported_rows: Mapped[int] = mapped_column(Integer, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, default=0)
    errors_json: Mapped[list] = mapped_column(JSON, default=list)
    imported_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
