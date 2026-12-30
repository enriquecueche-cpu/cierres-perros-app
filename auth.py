"""Gestión de usuarios, contraseñas con hash seguro (PBKDF2) y permisos personalizados."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

AUTH_DB_PATH = Path(__file__).parent / "data" / "usuarios.json"

PERMISOS_LABELS: dict[str, str] = {
    "perm_procesar": "Procesar y guardar cierres",
    "perm_resumen": "Ver resumen, costos y márgenes",
    "perm_catalogo": "Editar catálogo y recetas",
    "perm_exportar": "Ver tablas y exportar Excel/CSV",
    "perm_usuarios": "Gestionar usuarios y permisos",
}

PERMISOS_TODOS = {k: True for k in PERMISOS_LABELS}
PERMISOS_OPERADOR = {
    "perm_procesar": True,
    "perm_resumen": False,
    "perm_catalogo": False,
    "perm_exportar": False,
    "perm_usuarios": False,
}


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Devuelve (salt_hex, hash_hex) usando PBKDF2-HMAC-SHA256."""
    use_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(use_salt),
        iterations=120_000,
    ).hex()
    return use_salt, digest


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """Verifica una contraseña en tiempo constante."""
    if not salt or not expected_hash:
        return False
    _, candidate = hash_password(password, salt=salt)
    return hmac.compare_digest(candidate, expected_hash)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def load_users(path: Path = AUTH_DB_PATH) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def save_users(users: list[dict], path: Path = AUTH_DB_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(users, indent=2, ensure_ascii=False), encoding="utf-8")


def find_user(users: list[dict], email: str) -> dict | None:
    target = normalize_email(email)
    for u in users:
        if normalize_email(u.get("email", "")) == target:
            return u
    return None


def upsert_user(
    users: list[dict],
    email: str,
    nombre: str,
    rol: str,
    permisos: dict[str, bool],
    password: str | None = None,
    activo: bool = True,
    es_maestro: bool = False,
    path: Path = AUTH_DB_PATH,
) -> list[dict]:
    """Crea o actualiza un usuario por correo electrónico."""
    norm_email = normalize_email(email)
    if not norm_email or "@" not in norm_email:
        raise ValueError("Ingresa un correo electrónico válido.")

    existing = find_user(users, norm_email)
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # El admin maestro siempre mantiene activo y permiso de usuarios
    clean_perms = {k: bool(permisos.get(k, False)) for k in PERMISOS_LABELS}
    if es_maestro or (existing and existing.get("es_maestro")):
        clean_perms = dict(PERMISOS_TODOS)
        activo = True
        es_maestro = True
        rol = "Admin Maestro"

    if existing is None:
        if not password or len(password) < 4:
            raise ValueError("La contraseña debe tener al menos 4 caracteres.")
        salt, pw_hash = hash_password(password)
        users.append(
            {
                "email": norm_email,
                "nombre": nombre.strip() or norm_email.split("@")[0],
                "rol": rol.strip() or "Usuario",
                "es_maestro": es_maestro,
                "activo": activo,
                "salt": salt,
                "password_hash": pw_hash,
                "permisos": clean_perms,
                "creado_en": now_iso,
                "actualizado_en": now_iso,
            }
        )
    else:
        existing["nombre"] = nombre.strip() or existing.get("nombre", norm_email)
        existing["rol"] = rol.strip() or existing.get("rol", "Usuario")
        existing["es_maestro"] = es_maestro
        existing["activo"] = activo
        existing["permisos"] = clean_perms
        existing["actualizado_en"] = now_iso
        if password:
            if len(password) < 4:
                raise ValueError("La contraseña debe tener al menos 4 caracteres.")
            salt, pw_hash = hash_password(password)
            existing["salt"] = salt
            existing["password_hash"] = pw_hash

    save_users(users, path)
    return users


def delete_user(users: list[dict], email: str, path: Path = AUTH_DB_PATH) -> list[dict]:
    target = normalize_email(email)
    user = find_user(users, target)
    if user and user.get("es_maestro"):
        raise ValueError("No se puede eliminar al Administrador Maestro.")
    updated = [u for u in users if normalize_email(u.get("email", "")) != target]
    save_users(updated, path)
    return updated


def ensure_master_from_secrets(
    secret_user: str = "",
    secret_password: str = "",
    path: Path = AUTH_DB_PATH,
) -> list[dict]:
    """Si hay credenciales maestras en Secrets/ENV y no existe un maestro aún, lo crea."""
    users = load_users(path)
    has_master = any(u.get("es_maestro") for u in users)

    if not has_master and secret_user and secret_password:
        # Si en Secrets pusieron un usuario sin '@', le añadimos un identificador válido para el login
        master_email = normalize_email(secret_user)
        if "@" not in master_email:
            master_email = f"{master_email}@admin.local"
        return upsert_user(
            users=users,
            email=master_email,
            nombre=secret_user.strip(),
            rol="Admin Maestro",
            permisos=PERMISOS_TODOS,
            password=secret_password,
            activo=True,
            es_maestro=True,
            path=path,
        )
    return users


def authenticate(email_or_user: str, password: str, path: Path = AUTH_DB_PATH) -> dict | None:
    """Autentica por correo electrónico (o nombre de usuario exacto del maestro)."""
    users = load_users(path)
    raw = email_or_user.strip().lower()
    for u in users:
        if not u.get("activo", True):
            continue
        email_match = normalize_email(u.get("email", "")) == raw
        name_match = u.get("es_maestro") and normalize_email(u.get("nombre", "")) == raw
        local_match = u.get("es_maestro") and u.get("email", "").lower() == f"{raw}@admin.local"
        if (email_match or name_match or local_match) and verify_password(
            password, u.get("salt", ""), u.get("password_hash", "")
        ):
            return u
    return None
