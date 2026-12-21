import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.core.password_recovery import queue_request, replace_password
from app.core.recovery_config import Limits, enabled
from app.core.recovery_rate_limits import take
from app.db.database import engine
from app.schemas.password_recovery import ForgotPassword, RecoveryMessage, ResetPassword

UNUSABLE = "This reset link is invalid or no longer usable. Please request a new link."
ACCEPTED = "If an account exists for that email, we'll send a password reset link."
UNAVAILABLE = "Password recovery is temporarily unavailable. Please try again later."


def check_limit(wait: int) -> None:
    if wait:
        raise HTTPException(429, "Please wait before trying again.", headers={"Retry-After": str(wait)})


class RecoveryRoute(APIRoute):
    """Limit requests before validation and keep Pydantic input values out of every response."""

    def get_route_handler(self):
        handler = super().get_route_handler()
        reset = self.path.endswith("/reset-password")

        async def protected(request: Request):
            try:
                if not enabled("PASSWORD_RECOVERY_ENABLED"):
                    raise HTTPException(503, UNAVAILABLE)
                limits = Limits.load()
                request.state.limits = limits
                # Uvicorn's trusted-proxy configuration is the only forwarding boundary.
                address = request.client.host if request.client else "unknown"
                check_limit(await run_in_threadpool(
                    take, engine, limits, "reset_ip" if reset else "forgot_ip", address,
                    limits.reset_ip if reset else limits.forgot_ip, 15,
                ))
                try:
                    response = await handler(request)
                except RequestValidationError as error:
                    bad_token = reset and any("token" in item["loc"] for item in error.errors())
                    # A valid token with invalid password fields still counts as a submission.
                    if reset and not bad_token and isinstance(error.body, dict) and "token" in error.body:
                        check_limit(await run_in_threadpool(
                            take, engine, limits, "reset_token", error.body["token"], limits.token, 15,
                        ))
                    raise HTTPException(400 if bad_token else 422,
                                        UNUSABLE if bad_token else "Please check the submitted fields.") from None
            except HTTPException as error:
                response = JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)
            except (SQLAlchemyError, ValueError):
                response = JSONResponse({"detail": UNAVAILABLE}, status_code=503, headers={"Retry-After": "30"})
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

        return protected


router = APIRouter(prefix="/auth", tags=["Authentication"], route_class=RecoveryRoute)


@router.post("/forgot-password", status_code=202)
def forgot_password(data: ForgotPassword, request: Request) -> RecoveryMessage:
    start = time.monotonic()
    limits = request.state.limits
    email = str(data.email).strip().lower()
    wait = take(engine, limits, "forgot_address", email, limits.address, 30)
    queue_request(engine, email, suppressed=bool(wait))
    # Mask small lookup/FK differences without holding a PostgreSQL connection.
    time.sleep(max(0, 0.1 - (time.monotonic() - start)))
    return RecoveryMessage(message=ACCEPTED)


@router.post("/reset-password")
def reset_password(data: ResetPassword, request: Request) -> RecoveryMessage:
    limits = request.state.limits
    check_limit(take(engine, limits, "reset_token", data.token, limits.token, 15))
    if data.new_password != data.confirm_password:
        raise HTTPException(422, "Passwords must match.")
    if not replace_password(engine, data.token, data.new_password):
        raise HTTPException(400, UNUSABLE)
    return RecoveryMessage(message="Password updated. Please log in again.")
