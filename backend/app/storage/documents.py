"""Dedicated AES-GCM ciphertext and immutable private evidence adapters."""
import base64
import json
import os
from pathlib import Path
import re
import stat

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.documents.policy import MAX_BYTES

MAX_CIPHERTEXT = MAX_BYTES + 1024
KEY = re.compile(r"[a-f0-9]{32}", re.ASCII)


class DocumentStorageError(Exception):
    """Safe storage/encryption failure; no underlying names or secrets escape."""


def _key(key):
    if not isinstance(key, str) or not KEY.fullmatch(key):
        raise DocumentStorageError("Document storage operation failed.")
    return key


def _data(data):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_CIPHERTEXT:
        raise DocumentStorageError("Document storage operation failed.")
    return data


def _aad(owner, document_id, version, purpose):
    _key(document_id)
    if (not str(owner).isdigit() or int(owner) < 1 or not isinstance(version, int) or version < 1
            or purpose not in {"quarantine", "canonical"}):
        raise DocumentStorageError("Document encryption operation failed.")
    return json.dumps(["seller-document-v1", str(owner), document_id, version, purpose], separators=(",", ":")).encode()


def _encryption_key(policy, key_id):
    raw = base64.b64decode(policy.encryption_keys[key_id].get_secret_value(), validate=True)
    if len(raw) != 32:
        raise ValueError()
    return raw


def encrypt_document(policy, owner, id, version, purpose, raw):
    try:
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
            raise ValueError()
        nonce = os.urandom(12)
        ciphertext = nonce + AESGCM(_encryption_key(policy, policy.active_key)).encrypt(nonce, raw, _aad(owner, id, version, purpose))
        return policy.active_key, ciphertext
    except Exception:
        raise DocumentStorageError("Document encryption operation failed.") from None


def decrypt_document(policy, owner, id, version, purpose, key_id, ciphertext):
    try:
        _data(ciphertext)
        return AESGCM(_encryption_key(policy, key_id)).decrypt(ciphertext[:12], ciphertext[12:], _aad(owner, id, version, purpose))
    except Exception:
        raise DocumentStorageError("Document encryption operation failed.") from None


def _link(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _directory(path):
    for component in [*reversed(path.parents), path]:
        if component.exists() or component.is_symlink():
            if _link(component) or not component.is_dir():
                raise DocumentStorageError("Document storage operation failed.")


class LocalDocumentStorage:
    def __init__(self, directory):
        try:
            self.directory = Path(os.path.abspath(directory))
            _directory(self.directory)
            self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            _directory(self.directory)
            self.directory.chmod(0o700)
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def _path(self, key, version_id=None):
        _key(key)
        try:
            if version_id is not None:
                raise ValueError()
            _directory(self.directory)
            path = self.directory / key
            if path.exists() or path.is_symlink():
                info = path.lstat()
                if _link(path) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError()
            return path
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def put(self, key, ciphertext):
        _data(ciphertext)
        path = self._path(key)
        try:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(ciphertext)
                    stream.flush()
                    os.fsync(stream.fileno())
            except Exception:
                path.unlink(missing_ok=True)
                raise
            return None
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def get(self, key, version_id=None):
        path = self._path(key, version_id)
        try:
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            with os.fdopen(os.open(path, flags), "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError()
                return _data(stream.read(MAX_CIPHERTEXT + 1))
        except FileNotFoundError:
            raise FileNotFoundError("Document content is unavailable.") from None
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def delete(self, key, version_id=None):
        path = self._path(key, version_id)
        try:
            path.unlink(missing_ok=True)
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None


def _version(value):
    if not isinstance(value, str) or not value or value == "null" or len(value) > 1024 or any(ord(c) < 32 for c in value):
        raise DocumentStorageError("Document storage operation failed.")
    return value


def _missing(error):
    response = getattr(error, "response", {})
    headers = response.get("ResponseMetadata", {}).get("HTTPHeaders", {})
    if str(headers.get("x-amz-delete-marker", "false")).lower() == "true":
        return False
    return response.get("Error", {}).get("Code") in {"NoSuchKey", "NoSuchVersion", "NotFound", "404"}


class S3DocumentStorage:
    def __init__(self, bucket, region=None, kms_key_id=None, *, client=None):
        try:
            if not bucket or not kms_key_id:
                raise ValueError()
            self.bucket, self.kms_key_id = bucket, kms_key_id
            if client is None:
                import boto3
                from botocore.config import Config
                client = boto3.client("s3", region_name=region, use_ssl=True, config=Config(
                    connect_timeout=3, read_timeout=10, retries={"mode": "standard", "total_max_attempts": 3}))
            self.client = client
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def put(self, key, ciphertext):
        key = "seller-documents/" + _key(key)
        _data(ciphertext)
        try:
            result = self.client.put_object(Bucket=self.bucket, Key=key, Body=ciphertext,
                ContentType="application/octet-stream", ServerSideEncryption="aws:kms",
                SSEKMSKeyId=self.kms_key_id, IfNoneMatch="*")
            if result.get("DeleteMarker"):
                raise ValueError()
            return _version(result.get("VersionId"))
        except Exception:
            raise DocumentStorageError("Document storage operation failed.") from None

    def _head(self, key):
        result = self.client.head_object(Bucket=self.bucket, Key=key)
        if result.get("DeleteMarker"):
            raise DocumentStorageError("Document storage operation failed.")
        return _version(result.get("VersionId"))

    def get(self, key, version_id=None):
        key = "seller-documents/" + _key(key)
        try:
            version = _version(version_id) if version_id is not None else self._head(key)
            result = self.client.get_object(Bucket=self.bucket, Key=key, VersionId=version)
            body = result["Body"]
            try:
                if result.get("DeleteMarker"):
                    raise ValueError()
                return _data(body.read(MAX_CIPHERTEXT + 1))
            finally:
                body.close()
        except Exception as error:
            if _missing(error):
                raise FileNotFoundError("Document content is unavailable.") from None
            raise DocumentStorageError("Document storage operation failed.") from None

    def delete(self, key, version_id=None):
        key = "seller-documents/" + _key(key)
        try:
            version = _version(version_id) if version_id is not None else self._head(key)
            result = self.client.delete_object(Bucket=self.bucket, Key=key, VersionId=version)
            if result.get("DeleteMarker") or result.get("VersionId") != version:
                raise ValueError()
        except Exception as error:
            if _missing(error):
                return
            raise DocumentStorageError("Document storage operation failed.") from None


def get_document_storage(policy, environment):
    if policy.storage == "local" and environment != "production":
        return LocalDocumentStorage(policy.local_directory)
    if policy.storage == "s3":
        return S3DocumentStorage(policy.s3_bucket, policy.s3_region, policy.kms_key_id)
    raise DocumentStorageError("Document storage operation failed.")
