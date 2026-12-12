import json
import logging
from pathlib import Path
from typing import Any

import firebase_admin
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth, credentials

from app.config import settings

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)

_firebase_initialized = False
_firebase_init_error: str | None = None


def init_firebase() -> None:
    """Initialize Firebase Admin SDK once using service account or project ID."""
    global _firebase_initialized, _firebase_init_error
    if firebase_admin._apps:
        _firebase_initialized = True
        return

    try:
        sa_json = settings.firebase_service_account_json.strip()
        sa_path = settings.firebase_service_account_path.strip()
        if sa_json:
            cred = credentials.Certificate(json.loads(sa_json))
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
        elif sa_path:
            resolved = Path(sa_path)
            if not resolved.is_absolute():
                backend_dir = Path(__file__).resolve().parent.parent.parent
                project_root = backend_dir.parent
                if (project_root / sa_path).exists():
                    resolved = project_root / sa_path
                else:
                    resolved = backend_dir / sa_path
            if not resolved.exists():
                _firebase_init_error = f"Service account file not found: {resolved}"
                logger.warning(_firebase_init_error)
                return
            cred = credentials.Certificate(str(resolved))
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
        elif settings.firebase_project_id.strip():
            firebase_admin.initialize_app(
                options={"projectId": settings.firebase_project_id.strip()}
            )
            _firebase_initialized = True
        else:
            _firebase_init_error = (
                "Firebase Admin not configured (set FIREBASE_SERVICE_ACCOUNT_PATH "
                "or FIREBASE_PROJECT_ID in backend/.env)."
            )
            logger.warning(_firebase_init_error)
    except Exception as exc:
        _firebase_init_error = str(exc)
        logger.exception("Failed to initialize Firebase Admin SDK")


def firebase_status() -> dict[str, Any]:
    """Return Firebase Admin initialization status without exposing secrets."""
    return {
        "configured": _firebase_initialized,
        "error": _firebase_init_error,
    }


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """Verify the Firebase ID token from Authorization: Bearer <token>."""
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not _firebase_initialized:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase authentication is not configured on the backend",
        )

    try:
        decoded = auth.verify_id_token(creds.credentials)
        return {
            "uid": decoded["uid"],
            "email": decoded.get("email"),
            "name": decoded.get("name"),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
