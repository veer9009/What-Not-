"""Explicit evidence policy. Defaults never authorize collection or content access."""
import base64
from pathlib import Path, PurePosixPath
import re
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

MAX_BYTES = 5 * 1024 * 1024
ENTITY_TYPES = {"INDIVIDUAL", "REGISTERED_BUSINESS"}
SLUG = re.compile(r"[a-z][a-z0-9_-]{1,47}", re.ASCII)


class CategoryPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    label: str = Field(min_length=1, max_length=100)
    explanation: str = Field(min_length=1, max_length=500)
    allowed_for: list[Literal["INDIVIDUAL", "REGISTERED_BUSINESS"]] = Field(default_factory=list)
    required_for: list[Literal["INDIVIDUAL", "REGISTERED_BUSINESS"]] = Field(default_factory=list)
    formats: list[Literal["image/jpeg", "image/png"]] = Field(default_factory=lambda: ["image/jpeg", "image/png"])
    max_bytes: int = Field(default=MAX_BYTES, ge=1, le=MAX_BYTES)
    retention_seconds: dict[str, int] | None = None
    approval_validity_seconds: int | None = Field(default=None, ge=1)

    @field_validator("retention_seconds", mode="before")
    @classmethod
    def explicit_dispositions(cls, value):
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            value = {state: value for state in ("REJECTED", "SUPERSEDED", "EXPIRED")}
        if value is not None and (not isinstance(value, dict) or not value
                or any(state not in {"REJECTED", "SUPERSEDED", "EXPIRED", "QUARANTINED", "SCAN_FAILED", "APPROVED", "DELETED"}
                    or not isinstance(seconds, int) or isinstance(seconds, bool) or seconds <= 0
                    for state, seconds in value.items())):
            raise ValueError("Document retention dispositions are invalid.")
        return value

    @model_validator(mode="after")
    def bounded_category(self):
        if not set(self.required_for).issubset(self.allowed_for) or not self.formats:
            raise ValueError("Document category policy is invalid.")
        return self


class DocumentSecurity(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    collection_enabled: bool = False
    policy_version: str | None = Field(default=None, max_length=80)
    approval: str | None = Field(default=None, max_length=200,
        validation_alias=AliasChoices("approval", "policy_approval_reference"))
    privacy_notice_reference: str | None = Field(default=None, max_length=500)
    privacy_notice_version: str | None = Field(default=None, max_length=100)
    retention_policy_reference: str | None = Field(default=None, max_length=200)
    categories: dict[str, CategoryPolicy] = Field(default_factory=dict)
    reviewer_assignments: dict[str, dict[str, list[str]]] = Field(default_factory=dict, repr=False)
    max_current_categories: int = Field(default=10, ge=1, le=10)
    max_versions: int = Field(default=50, ge=1, le=50)
    active_key: str | None = None
    encryption_keys: dict[str, SecretStr] = Field(default_factory=dict, repr=False)
    local_directory: Path = Path(__file__).resolve().parents[2] / ".private-seller-documents"
    storage: Literal["local", "s3"] = "local"
    s3_bucket: str | None = None
    s3_region: str | None = None
    kms_key_id: str | None = None
    scanner_unix_socket: str | None = None
    scanner_host: Literal["127.0.0.1"] = "127.0.0.1"
    scanner_port: int | None = Field(default=None, ge=1, le=65535)
    scanner_timeout: float = Field(default=5, ge=.01, le=20)

    @model_validator(mode="after")
    def configuration(self):
        if any(not SLUG.fullmatch(slug) or slug == "gst-manual" for slug in self.categories):
            raise ValueError("Document categories require safe identifiers.")
        if len(self.categories) > self.max_current_categories:
            raise ValueError("Document category limit exceeded.")
        for reviewer, owners in self.reviewer_assignments.items():
            if not re.fullmatch(r"[1-9][0-9]*", reviewer):
                raise ValueError("Document reviewer assignments are invalid.")
            for owner, categories in owners.items():
                if (not re.fullmatch(r"[1-9][0-9]*", owner) or owner == reviewer
                        or not categories or any(c not in self.categories and c != "gst-manual" for c in categories)):
                    raise ValueError("Document reviewer assignments are invalid.")
        keys = []
        for key_id, secret in self.encryption_keys.items():
            try:
                decoded = base64.b64decode(secret.get_secret_value(), validate=True)
            except Exception:
                raise ValueError("Document encryption configuration is invalid.") from None
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", key_id) or len(decoded) != 32:
                raise ValueError("Document encryption configuration is invalid.")
            keys.append(decoded)
        if (len(keys) != len(set(keys)) or bool(self.active_key) != bool(keys)
                or self.active_key and self.active_key not in self.encryption_keys):
            raise ValueError("Document encryption configuration is invalid.")
        if self.scanner_unix_socket and (not PurePosixPath(self.scanner_unix_socket).is_absolute() or self.scanner_port):
            raise ValueError("Document scanner configuration is invalid.")
        if self.storage == "s3" and (not self.s3_bucket or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", self.s3_bucket)
                or not self.kms_key_id):
            raise ValueError("Document storage configuration is invalid.")
        return self

    def ready(self) -> bool:
        return bool(all(value and value.strip() for value in (self.policy_version, self.approval,
            self.privacy_notice_reference, self.privacy_notice_version, self.retention_policy_reference))
            and self.categories and all(c.allowed_for and c.retention_seconds
                and {"REJECTED", "SUPERSEDED", "EXPIRED"}.issubset(c.retention_seconds) for c in self.categories.values())
            and self.active_key in self.encryption_keys
            and (self.scanner_unix_socket or self.scanner_port) and self.reviewer_assignments)

    def validate_environment(self, environment, other_key_material):
        for secret in self.encryption_keys.values():
            encoded = secret.get_secret_value()
            decoded = base64.b64decode(encoded, validate=True)
            for other in other_key_material:
                if hasattr(other, "get_secret_value"):
                    other = other.get_secret_value()
                if isinstance(other, str):
                    if other == encoded or other.encode() == decoded:
                        raise ValueError("Document encryption keys must be independent.")
                    try:
                        if base64.b64decode(other, validate=True) == decoded:
                            raise ValueError("Document encryption keys must be independent.")
                    except (base64.binascii.Error, UnicodeEncodeError):
                        pass
                elif isinstance(other, bytes) and other in (decoded, encoded.encode()):
                    raise ValueError("Document encryption keys must be independent.")
        if self.collection_enabled and not self.ready():
            raise ValueError("Document collection prerequisites are incomplete.")
        if environment == "production" and (self.collection_enabled or self.ready()):
            if self.storage != "s3" or not self.scanner_unix_socket or self.scanner_port:
                raise ValueError("Production documents require private S3 and local IPC scanning.")
        return self

    def category(self, slug, entity_type):
        category = self.categories.get(slug)
        if category is None or entity_type not in category.allowed_for:
            raise ValueError("Document category is unavailable.")
        return category

    def scoped(self, reviewer, owner, category) -> bool:
        return str(reviewer) != str(owner) and category in self.reviewer_assignments.get(str(reviewer), {}).get(str(owner), [])

    def public(self):
        return {"version": self.policy_version, "privacy_notice_reference": self.privacy_notice_reference,
            "privacy_notice_version": self.privacy_notice_version,
            "categories": [{"id": slug, **category.model_dump(include={"label", "explanation", "allowed_for",
                "required_for", "formats", "max_bytes"})} for slug, category in self.categories.items()]}
