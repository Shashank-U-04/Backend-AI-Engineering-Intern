"""What credentials, sessions and users look like on the wire.

Same trick as `app/models.py`: one Pydantic definition does the
validating *and* the documenting, so Swagger cannot describe a request
body the code does not actually accept.
"""

from pydantic import BaseModel, Field, field_validator


def _required(value: str) -> str:
    """Reject a field that is present but empty.

    `{"email": ""}` is a missing email wearing a disguise. Catching it
    here means both `/auth` routes get the assignment's 400 for free.
    """
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be empty")
    return cleaned


class Credentials(BaseModel):
    """An email and a password, on their way to Supabase.

    Deliberately thin. There is no email-format regex and no minimum
    password length, because Supabase enforces both and is the authority
    on them - it is the thing that has to deliver mail to the address and
    the thing that stores the password. A second copy of those rules here
    would be a second source of truth, and the day someone raises the
    minimum length in the dashboard it would start rejecting passwords
    the provider is perfectly happy with.

    What this model *does* enforce is presence, which is the one rule the
    assignment puts on this side of the wire: missing or blank is 400,
    and it never reaches the network.
    """

    email: str = Field(..., description="The account's email address.")
    password: str = Field(..., description="The account's password.")

    _validate_email = field_validator("email")(_required)
    _validate_password = field_validator("password")(_required)

    model_config = {
        "json_schema_extra": {
            "example": {"email": "test@example.com", "password": "password123"}
        }
    }


class AuthUser(BaseModel):
    """A user, reduced to the three facts a client is entitled to see.

    Supabase returns a great deal more - app metadata, provider
    identities, phone, confirmation timestamps, the raw JWT payload. Most
    of it is either internal or nobody's business, so this model names
    what goes out rather than forwarding the provider's object wholesale.

    That is the difference between a response and a passthrough: a
    passthrough leaks whatever the upstream adds next.
    """

    id: str = Field(..., description="Supabase's permanent id for this user.")
    email: str | None = Field(None, description="The address the account was created with.")
    created_at: str | None = Field(None, description="When the account was created.")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "0f1c2d3e-4a5b-6c7d-8e9f-0a1b2c3d4e5f",
                "email": "test@example.com",
                "created_at": "2026-08-07T09:14:22.418Z",
            }
        }
    }


class SignUpResult(BaseModel):
    """What `POST /auth/signup` returns: the new user, and one warning."""

    user: AuthUser
    email_confirmation_required: bool = Field(
        ...,
        description=(
            "True when the project requires the address to be confirmed before "
            "login will work. Signup still succeeded - but logging in will "
            "return 401 until the link in the email is clicked."
        ),
    )


class Session(BaseModel):
    """What `POST /auth/login` returns: the pass, and how long it lasts.

    `access_token` is the JWT that opens protected doors. It is short
    lived on purpose - an hour by default - so a leaked one stops working
    on its own. `refresh_token` is how a client gets the next one without
    making the user type their password again.
    """

    access_token: str = Field(..., description="The JWT to send as `Authorization: Bearer <token>`.")
    refresh_token: str = Field(..., description="Used to obtain a new access token when this one expires.")
    token_type: str = Field("bearer", description="How to present the access token.")
    expires_in: int | None = Field(None, description="Seconds until the access token expires.")
    user: AuthUser
