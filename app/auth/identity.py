"""Picks the identity provider. The auth half of `app/store.py`.

One module-level object, built once from the environment, plus the
dependency that hands it to routes:

    provider = SupabaseIdentityProvider(client.auth) if configured else None

`get_provider` is what routes actually depend on, and routing it through
a FastAPI dependency rather than importing the object directly is what
makes the whole route layer testable: a test calls
`app.dependency_overrides[get_provider] = lambda: FakeIdentityProvider()`
and every endpoint runs end to end with no Supabase, no network and no
credentials anywhere.
"""

from app.auth.client import build_client
from app.auth.errors import AuthUnavailable
from app.auth.provider import IdentityProvider


def build_provider() -> IdentityProvider | None:
    """Construct the provider, or None when auth is switched off."""
    client = build_client()
    if client is None:
        return None

    from app.auth.supabase_provider import SupabaseIdentityProvider

    return SupabaseIdentityProvider(client.auth)


# One provider shared by the whole process - a stateless gateway to
# Supabase, holding no session of its own.
provider: IdentityProvider | None = build_provider()


def get_provider() -> IdentityProvider:
    """FastAPI dependency: the live provider, or 503 if there is none.

    Refusing here rather than at startup is the deliberate part. An
    unconfigured Supabase disables the auth routes; it does not stop the
    task endpoints, which have never needed it.
    """
    if provider is None:
        raise AuthUnavailable()
    return provider
