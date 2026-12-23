from sqlalchemy import text

from app.db.session import engine


def test_database_connection():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database(), current_user")
            )

            database, user = result.fetchone()

            print("PostgreSQL connected successfully!")
            print(f"Database: {database}")
            print(f"User: {user}")

    except Exception as error:
        print("PostgreSQL connection failed!")
        print(f"Error: {error}")


if __name__ == "__main__":
    test_database_connection()