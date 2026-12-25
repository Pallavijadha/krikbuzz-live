
from getpass import getpass

from app.db.session import SessionLocal
from app.models.user import User
from app.core.security import hash_password


def create_admin():
    name = input("Admin name: ").strip()
    email = input("Admin email: ").strip().lower()

    if not name or not email:
        print("Name and email are required.")
        return

    password = getpass("Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if len(password) < 8:
        print("Password must contain at least 8 characters.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    db = SessionLocal()

    try:
        existing_user = (
            db.query(User)
            .filter(User.email == email)
            .first()
        )

        if existing_user:
            print("This email already exists. No changes made.")
            return

        admin = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print("Admin account created successfully.")
        print("Admin ID:", admin.id)
        print("Role:", admin.role)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
