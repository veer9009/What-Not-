"""Synthetic private document boundaries; no AWS or real scanner is used."""
import base64
import io
import socket
import struct
import threading
import time
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin


def policy(**overrides):
    from app.documents.policy import DocumentSecurity
    values = dict(policy_version="synthetic-v1", approval="synthetic-only",
        privacy_notice_reference="synthetic-notice", privacy_notice_version="v1",
        retention_policy_reference="synthetic-retention", active_key="test",
        encryption_keys={"test": base64.b64encode(b"d" * 32).decode()},
        scanner_port=12345, reviewer_assignments={"2": {"1": ["synthetic"]}},
        categories={"synthetic": dict(label="Synthetic evidence", explanation="Test pixels only",
            allowed_for=["INDIVIDUAL"], required_for=[], formats=["image/png", "image/jpeg"],
            retention_seconds=60)})
    values.update(overrides)
    return DocumentSecurity(**values)


def pixels(fmt="PNG"):
    out = io.BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("private", "synthetic metadata")
    Image.new("RGB", (8, 8), "blue").save(out, fmt, **({"pnginfo": metadata} if fmt == "PNG" else {}))
    return out.getvalue()


def test_default_policy_disables_intake_and_has_no_content_access():
    from app.documents.policy import DocumentSecurity
    value = DocumentSecurity()
    assert not value.collection_enabled and not value.ready()
    assert value.public()["categories"] == []
    assert not value.scoped(2, 1, "synthetic")

def test_policy_version_fits_persisted_limit():
    assert policy(policy_version='v'*80).policy_version == 'v'*80
    with pytest.raises(ValueError):
        policy(policy_version='v'*81)


@pytest.mark.parametrize("missing", ["approval", "policy_version", "privacy_notice_reference",
    "privacy_notice_version", "retention_policy_reference", "active_key", "scanner_port"])
def test_collection_requires_each_prerequisite(missing):
    with pytest.raises(ValueError):
        value = policy(collection_enabled=True, **{missing: None})
        value.validate_environment("test", [])


def test_policy_exposes_only_public_fields_and_exact_scope():
    value = policy()
    assert value.ready()
    assert value.scoped(2, 1, "synthetic")
    assert not value.scoped(2, 3, "synthetic")
    assert not value.scoped(1, 1, "synthetic")
    assert value.category("synthetic", "INDIVIDUAL").max_bytes == 5 * 1024 * 1024
    with pytest.raises(ValueError):
        value.category("synthetic", "REGISTERED_BUSINESS")
    assert "encryption_keys" not in value.public()


@pytest.mark.parametrize("other", [b"d" * 32, "d" * 32, base64.b64encode(b"d" * 32).decode()])
def test_document_keys_cannot_reuse_other_secrets(other):
    with pytest.raises(ValueError):
        policy().validate_environment("test", [other])


@pytest.mark.parametrize("overrides", [{"max_versions": 51}, {"max_current_categories": 11},
    {"encryption_keys": {"test": "bad"}}, {"scanner_host": "example.com"},
    {"categories": {"../bad": dict(label="x", explanation="x", allowed_for=["INDIVIDUAL"])}}])
def test_policy_rejects_unsafe_configuration(overrides):
    with pytest.raises(ValueError):
        policy(**overrides).validate_environment("test", [])


def test_production_forbids_local_storage_and_tcp_scanner():
    with pytest.raises(ValueError):
        policy(collection_enabled=True).validate_environment("production", [])


def test_production_unix_socket_policy_accepts_absolute_posix_path():
    value = policy(collection_enabled=True, storage="s3", s3_bucket="synthetic-bucket",
        kms_key_id="synthetic-kms", scanner_port=None, scanner_unix_socket="/run/synthetic-clamd.sock")
    value.validate_environment("production", [])
    assert value.ready()


def test_state_retention_map_and_approval_alias_are_explicit():
    from app.documents.policy import DocumentSecurity
    data = policy().model_dump()
    data.pop("approval")
    data["policy_approval_reference"] = "synthetic-only"
    data["categories"]["synthetic"]["retention_seconds"] = {"REJECTED": 10, "SUPERSEDED": 20, "EXPIRED": 30}
    value = DocumentSecurity(**data)
    assert value.ready() and value.categories["synthetic"].retention_seconds["SUPERSEDED"] == 20
    data["categories"]["synthetic"]["retention_seconds"].pop("EXPIRED")
    assert not DocumentSecurity(**data).ready()


def test_category_slug_matches_persistence_bounds_and_accepts_underscore():
    data = policy().model_dump()
    category = data["categories"].pop("synthetic")
    data["categories"]["synthetic_test"] = category
    data["reviewer_assignments"] = {"2": {"1": ["synthetic_test"]}}
    from app.documents.policy import DocumentSecurity
    assert DocumentSecurity(**data).category("synthetic_test", "INDIVIDUAL")
    data["categories"] = {"x" * 49: category}
    with pytest.raises(ValueError): DocumentSecurity(**data)


@pytest.mark.parametrize("name", ["../x.png", "a/b.png", "a\\b.png", "a:stream", "CON.png",
    ".", "..", "a\x00.png", "a\n.png", "a.", "a ", "x" * 129, ""])
def test_unsafe_filenames_rejected(name):
    from app.documents.validation import validate_filename
    with pytest.raises(ValueError):
        validate_filename(name)


@pytest.mark.parametrize("fmt,media", [("PNG", "image/png"), ("JPEG", "image/jpeg")])
def test_canonical_images_strip_metadata(fmt, media):
    from app.documents.validation import canonical_document, validate_filename
    validate_filename("synthetic.png")
    output, kind = canonical_document(pixels(fmt), media, policy().category("synthetic", "INDIVIDUAL"))
    assert kind == media
    with Image.open(io.BytesIO(output)) as image:
        assert image.size == (8, 8) and "private" not in image.info and not image.getexif()


@pytest.mark.parametrize("raw,media", [(b"%PDF-1.0", "application/pdf"),
    (pixels(), "image/jpeg"), (pixels() + b"executable", "image/png"),
    (pixels("JPEG") + b"executable", "image/jpeg"), (pixels()[:-4], "image/png"),
    (b"x" * (5 * 1024 * 1024 + 1), "image/png")], ids=["pdf", "mime", "png-tail", "jpeg-tail", "truncated", "size"])
def test_invalid_containers_and_size_rejected(raw, media):
    from app.documents.validation import canonical_document
    with pytest.raises(ValueError):
        canonical_document(raw, media, policy().category("synthetic", "INDIVIDUAL"))


def test_animation_and_pixel_bounds_rejected():
    from app.documents.validation import canonical_document
    category = policy().category("synthetic", "INDIVIDUAL")
    out = io.BytesIO()
    Image.new("RGB", (8, 8)).save(out, "PNG", save_all=True,
        append_images=[Image.new("RGB", (8, 8), "red")], duration=100, loop=0)
    with pytest.raises(ValueError):
        canonical_document(out.getvalue(), "image/png", category)
    out = io.BytesIO()
    Image.new("1", (8001, 1)).save(out, "PNG")
    with pytest.raises(ValueError):
        canonical_document(out.getvalue(), "image/png", category)


def test_encryption_binds_identity_version_purpose_and_authenticates():
    from app.storage.documents import encrypt_document, decrypt_document, DocumentStorageError
    value = policy()
    key_id, sealed = encrypt_document(value, 1, "a" * 32, 1, "quarantine", b"synthetic")
    assert b"synthetic" not in sealed
    assert decrypt_document(value, 1, "a" * 32, 1, "quarantine", key_id, sealed) == b"synthetic"
    for owner, doc, version, purpose in [(2, "a"*32, 1, "quarantine"),
        (1, "b"*32, 1, "quarantine"), (1, "a"*32, 2, "quarantine"), (1, "a"*32, 1, "canonical")]:
        with pytest.raises(DocumentStorageError):
            decrypt_document(value, owner, doc, version, purpose, key_id, sealed)
    with pytest.raises(DocumentStorageError):
        decrypt_document(value, 1, "a"*32, 1, "quarantine", key_id, sealed[:-1]+bytes([sealed[-1]^1]))


def test_local_storage_is_private_immutable_bounded_and_idempotent(tmp_path):
    from app.storage.documents import LocalDocumentStorage, DocumentStorageError, get_document_storage
    store = LocalDocumentStorage(tmp_path / "private")
    key = "a"*32
    assert store.put(key, b"ciphertext") is None
    assert store.get(key) == b"ciphertext"
    with pytest.raises(DocumentStorageError): store.put(key, b"replace")
    with pytest.raises(DocumentStorageError): store.put("../bad", b"x")
    with pytest.raises(DocumentStorageError): store.put("b"*32, b"x"*(5*1024*1024+1025))
    store.delete(key)
    store.delete(key)
    with pytest.raises(FileNotFoundError): store.get(key)
    with pytest.raises(DocumentStorageError): get_document_storage(policy(), "production")


def test_local_storage_rejects_symbolic_links(tmp_path):
    from app.storage.documents import LocalDocumentStorage, DocumentStorageError
    target = tmp_path / "outside"
    target.mkdir()
    link = tmp_path / "link"
    try: link.symlink_to(target, target_is_directory=True)
    except OSError: pytest.skip("OS does not permit unprivileged symlink creation")
    with pytest.raises(DocumentStorageError): LocalDocumentStorage(link)


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.removed = []
    def put_object(self, **args):
        assert args["ServerSideEncryption"] == "aws:kms" and args["SSEKMSKeyId"] == "synthetic-kms"
        assert args["IfNoneMatch"] == "*" and "ACL" not in args
        self.objects[(args["Key"], "v1")] = args["Body"]
        return {"VersionId": "v1"}
    def get_object(self, **args):
        return {"Body": io.BytesIO(self.objects[(args["Key"], args["VersionId"])])}
    def head_object(self, **args): return {"VersionId": "v1"}
    def delete_object(self, **args):
        version = args.get("VersionId")
        assert version == "v1", "a delete marker cannot remove physical ciphertext"
        self.objects.pop((args["Key"], version), None)
        self.removed.append(version)
        return {"VersionId": version}


def test_s3_exact_version_read_delete_and_owned_orphan_head():
    from app.storage.documents import S3DocumentStorage
    fake = FakeS3()
    store = S3DocumentStorage("synthetic-bucket", kms_key_id="synthetic-kms", client=fake)
    key = "a"*32
    assert store.put(key, b"ciphertext") == "v1"
    assert store.get(key, "v1") == b"ciphertext"
    store.delete(key, "v1")
    assert not fake.objects
    store.put(key, b"orphan")
    store.delete(key)
    assert not fake.objects and fake.removed == ["v1", "v1"]


@pytest.mark.parametrize("response", [{}, {"VersionId": "null"}, {"DeleteMarker": True, "VersionId": "marker"}])
def test_s3_never_reports_marker_or_unversioned_write_as_success(response):
    from app.storage.documents import S3DocumentStorage, DocumentStorageError
    fake = FakeS3()
    fake.put_object = lambda **kw: response
    store = S3DocumentStorage("synthetic-bucket", kms_key_id="synthetic-kms", client=fake)
    with pytest.raises(DocumentStorageError): store.put("a"*32, b"ciphertext")
    fake.delete_object = lambda **kw: response
    with pytest.raises(DocumentStorageError): store.delete("a"*32, "v1")


def test_orphan_head_delete_marker_is_not_physical_deletion():
    from app.storage.documents import S3DocumentStorage, DocumentStorageError
    class MarkerError(Exception):
        response = {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPHeaders": {"x-amz-delete-marker": "true"}}}
    fake = FakeS3()
    def hidden(**kwargs): raise MarkerError()
    fake.head_object = hidden
    store = S3DocumentStorage("synthetic-bucket", kms_key_id="synthetic-kms", client=fake)
    with pytest.raises(DocumentStorageError): store.delete("a"*32)


def simulated_scanner(response, delay=0):
    """Controlled protocol fixture, not an antivirus certification."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    errors = []
    def serve():
        try:
            with server, server.accept()[0] as conn:
                conn.settimeout(2)
                def read(n):
                    out = b""
                    while len(out) < n:
                        part = conn.recv(n-len(out))
                        if not part: raise AssertionError("truncated INSTREAM")
                        out += part
                    return out
                assert read(10) == b"zINSTREAM\0"
                body = b""
                while True:
                    length = struct.unpack("!I", read(4))[0]
                    if not length: break
                    body += read(length)
                assert body == b"synthetic"
                time.sleep(delay)
                if isinstance(response, list):
                    for fragment in response:
                        conn.sendall(fragment)
                        time.sleep(.03)
                else:
                    conn.sendall(response)
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as exc: errors.append(exc)
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return port, thread, errors


@pytest.mark.parametrize("reply,error", [(b"stream: OK\0", None),
    (b"stream: synthetic FOUND\0", "MalwareDetected"), (b"stream: OK\0junk", "ScannerUnavailable"),
    (b"OK\0", "ScannerUnavailable"), (b"stream: ERROR\0", "ScannerUnavailable"),
    (b"x"*300, "ScannerUnavailable")])
def test_scanner_protocol_fail_closed(reply, error):
    from app.documents import scanner
    port, thread, errors = simulated_scanner(reply)
    value = scanner.ClamAvScanner(policy(scanner_port=port), "test")
    if error:
        with pytest.raises(getattr(scanner, error)): value.scan(b"synthetic")
    else: assert value.scan(b"synthetic") is None
    thread.join(3)
    assert not thread.is_alive() and not errors


def test_scanner_timeout_and_unavailable_fail_closed():
    from app.documents.scanner import ClamAvScanner, ScannerUnavailable
    port, thread, errors = simulated_scanner(b"stream: OK\0", delay=.2)
    with pytest.raises(ScannerUnavailable):
        ClamAvScanner(policy(scanner_port=port, scanner_timeout=.05), "test").scan(b"synthetic")
    thread.join(3)
    assert not errors
    with pytest.raises(ScannerUnavailable):
        ClamAvScanner(policy(scanner_port=port, scanner_timeout=.05), "test").scan(b"synthetic")


def test_scanner_rejects_fragmented_extra_reply_after_clean_terminator():
    from app.documents.scanner import ClamAvScanner, ScannerUnavailable
    port, thread, errors = simulated_scanner([b"stream: OK\0", b"unexpected"])
    with pytest.raises(ScannerUnavailable):
        ClamAvScanner(policy(scanner_port=port), "test").scan(b"synthetic")
    thread.join(3)
    assert not errors
