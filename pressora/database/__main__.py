"""Initialize the default local Pressora SQLite database."""

from pressora.database.connection import DEFAULT_DATABASE_PATH, initialize_database


def main() -> None:
    database = initialize_database()
    database.close()
    print(f"Initialized Pressora database at: {DEFAULT_DATABASE_PATH}")


if __name__ == "__main__":
    main()
