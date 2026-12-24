from fastapi_users.password import PasswordHelper

password_helper = PasswordHelper()


ALGORITHM = "HS256"


def verify_password(
    plain_password: str, hashed_password: str
) -> tuple[bool, str | None]:
    return password_helper.verify_and_update(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return password_helper.hash(password)
