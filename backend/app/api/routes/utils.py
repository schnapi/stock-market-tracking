from fastapi import APIRouter, Depends
from pydantic.networks import EmailStr
from sqlmodel import SQLModel

from app.core.config import settings
from app.core.email import EmailData, render_email_template, send_email
from app.modules.auth.dependencies import get_current_active_superuser

router = APIRouter(prefix="/utils", tags=["utils"])


class Message(SQLModel):
    message: str


def generate_test_email(email_to: EmailStr) -> EmailData:
    subject = f"{settings.PROJECT_NAME} - Test email"
    html_content = render_email_template(
        template_name="test_email.html",
        context={"project_name": settings.PROJECT_NAME, "email": email_to},
    )
    return EmailData(html_content=html_content, subject=subject)


@router.post(
    "/test-email/",
    dependencies=[Depends(get_current_active_superuser)],
    status_code=201,
)
def test_email(email_to: EmailStr) -> Message:
    """
    Test emails.
    """
    email_data = generate_test_email(email_to=email_to)
    send_email(
        email_to=email_to,
        subject=email_data.subject,
        html_content=email_data.html_content,
    )
    return Message(message="Test email sent")


@router.get("/health-check/")
async def health_check() -> bool:
    return True
