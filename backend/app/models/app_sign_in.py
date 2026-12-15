import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class App_Sign_In(Base):
    """
    One sign-in of WorkIt Auto Apply (KAN-723, W5; app/services/app_sign_in.py
    is the one writer): the one-time code the website's /app-sign-in page asked
    for, bound to the app's PKCE challenge, and when the app traded it for a
    session. Only the code's sha256 is kept, and only for an hour. Goes with the
    account.
    """

    __tablename__ = "app_sign_ins"

    code_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"), index=True)
    # base64url(sha256(verifier)), RFC 7636's S256
    challenge: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # NULL until the app trades the code, right verifier or not: a code goes once
    traded_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))


class App_Session(Base):
    """
    A Supabase session WorkIt made (KAN-723, D28 and D36; app/services/app_sign_in.py
    is the one writer), by the session_id every access token of it carries,
    which stays the same across refreshes. `kind` says who holds it: `app`,
    WorkIt Auto Apply's own (the trade of an app sign-in), or `web_view`, the
    one the app's web view shows the website with (the trade of a web view
    code). Only an `app` session downloads the Fill engine; a session WorkIt
    never made (any browser's) is on no row. Goes with the account.
    """

    __tablename__ = "app_sessions"
    __table_args__ = (CheckConstraint("kind IN ('app', 'web_view')", name="app_sessions_kind_check"),)

    session_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Web_View_Code(Base):
    """
    One hand-over of a session to WorkIt Auto Apply's web view (D36): the
    one-time code the app asked for with its own session, which the website's
    /app-session route trades for a new session. Only the code's sha256 is
    kept, and only for an hour. Goes with the account.
    """

    __tablename__ = "web_view_codes"

    code_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # NULL until the website trades the code: a code goes once
    traded_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
