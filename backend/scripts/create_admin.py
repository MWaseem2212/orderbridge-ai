from getpass import getpass

from sqlalchemy import select

from backend.core.database import SessionLocal
from backend.core.security import hash_password
from backend.models.user import User
from backend.models.order import Order  # noqa: F401
from backend.models.document import OrderDocument  # noqa: F401


def main():
    email = input("Administrator email: ").strip().lower()
    full_name = input("Administrator full name: ").strip()

    if not email or "@" not in email:
        raise SystemExit("A valid email address is required.")

    if len(full_name) < 2 or len(full_name) > 100:
        raise SystemExit("Full name must contain 2 to 100 characters.")

    password = getpass("Administrator password (hidden): ")
    confirmation = getpass("Confirm password (hidden): ")

    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    if len(password) < 12 or len(password) > 128:
        raise SystemExit("Password must contain 12 to 128 characters.")

    with SessionLocal() as db:
        existing_admin = db.scalar(
            select(User.id).where(User.role == "admin")
        )

        if existing_admin is not None:
            raise SystemExit(
                "An administrator already exists. Bootstrap is disabled."
            )

        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user is not None:
            raise SystemExit(
                "This email already belongs to an account. "
                "Bootstrap will not promote an existing account."
            )

        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(user)
        db.commit()

    print("Initial administrator created successfully.")
    print("You can now sign in through the OrderBridge AI frontend.")


if __name__ == "__main__":
    main()
