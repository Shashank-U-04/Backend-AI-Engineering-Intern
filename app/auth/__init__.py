"""Authentication: who the caller is, and whether they may come in.

Everything in this package exists to answer one question at the door of a
protected route - *is this token real, and whose is it?* - without this
service ever seeing a password, storing a password hash, or signing a
token itself.

That work belongs to an **identity provider**, and here it is Supabase.
The shape of the arrangement:

    client  --(email, password)-->  Supabase   issues a signed JWT
    client  --(Bearer <jwt>)----->  this API   verifies it with Supabase
                                               and opens the door

Rolling your own would mean choosing a password hash, getting the cost
factor right, storing a signing secret, handling rotation, expiry,
refresh, and email confirmation. Each of those is a well-known way to
leak every account you have. Delegating them is not laziness, it is the
recommended answer.

The layout mirrors `app/storage/`, for the same reason:

    provider.py           the interface - what an identity provider must do
    supabase_provider.py  the one real implementation
    identity.py           builds it from the environment
    guard.py              the FastAPI dependency protected routes depend on
    models.py             what a session and a user look like on the wire
    errors.py             auth failures as domain exceptions, not HTTP
"""
