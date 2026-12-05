import ipaddress
import os

DEFAULT_BIND_HOST = "127.0.0.1"
DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def load_service_config(environ=None):
    values = os.environ if environ is None else environ
    bind_host = values.get("CAD_SERVICE_BIND_HOST", DEFAULT_BIND_HOST).strip() or DEFAULT_BIND_HOST
    origins_value = values.get("CAD_SERVICE_ALLOWED_ORIGINS")
    if origins_value is None:
        allowed_origins = DEFAULT_ALLOWED_ORIGINS
    else:
        allowed_origins = tuple(dict.fromkeys(
            origin.strip() for origin in origins_value.split(",") if origin.strip()
        ))

    try:
        is_loopback = ipaddress.ip_address(bind_host).is_loopback
    except ValueError:
        is_loopback = bind_host.lower() == "localhost"

    if not is_loopback and "*" in allowed_origins:
        raise ValueError("Wildcard CORS origins are not allowed when the CAD service binds externally.")

    return bind_host, allowed_origins