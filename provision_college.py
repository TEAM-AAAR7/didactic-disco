
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


SOURCE_DIR = Path(__file__).resolve().parent


def run_command(command, destination, environment):
    print("\nRunning:", " ".join(command))

    result = subprocess.run(
        command,
        cwd=destination,
        env=environment,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {result.returncode}: "
            f"{' '.join(command)}"
        )


def main():
    print("=" * 60)
    print("ARETE - COLLEGE INSTALLATION PROVISIONER")
    print("=" * 60)

    college_name = input("\nCollege name: ").strip()

    if len(college_name) < 2:
        print("College name must contain at least 2 characters.")
        return

    folder_name = re.sub(
        r"[^A-Za-z0-9_-]+",
        "_",
        college_name
    ).strip("_")

    if not folder_name:
        print("Invalid college name.")
        return

    default_parent = SOURCE_DIR.parent
    destination_parent = Path(
        input(
            f"\nInstallation location "
            f"[{default_parent}]: "
        ).strip().strip('"')
        or default_parent
    ).expanduser().resolve()

    destination = destination_parent / f"ARETE_{folder_name}"

    if destination.exists():
        print(f"\nERROR: This folder already exists:\n{destination}")
        print("Choose another location or folder name.")
        return

    # Prevent copying the project into itself.
    if destination == SOURCE_DIR or SOURCE_DIR in destination.parents:
        print("\nERROR: Choose a location outside the current project.")
        return

    print(f"\nPreparing installation:\n{destination}")

    ignored = shutil.ignore_patterns(
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "*.pyc",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "instance",
        ".env",
        "ARETE_*.zip",
    )

    try:
        destination_parent.mkdir(parents=True, exist_ok=True)

        shutil.copytree(
            SOURCE_DIR,
            destination,
            ignore=ignored,
        )

        instance_dir = destination / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)

        secret_key = secrets.token_hex(32)

        env_file = destination / ".env"
        env_file.write_text(
            f"SECRET_KEY={secret_key}\n"
            f"ARETE_INSTANCE_DIR=instance\n"
            f"DATABASE_URL=sqlite:///instance/app.db\n",
            encoding="utf-8",
        )

        environment = os.environ.copy()
        environment["SECRET_KEY"] = secret_key
        environment["ARETE_INSTANCE_DIR"] = str(instance_dir)
        environment["DATABASE_URL"] = (
            f"sqlite:///{(instance_dir / 'app.db').as_posix()}"
        )

        python = sys.executable

        print("\n1/3: Installing database migrations...")
        run_command(
            [python, "-m", "flask", "--app", "run.py", "db", "upgrade"],
            destination,
            environment,
        )

        print("\n2/3: Preparing academic data...")
        seed_file = destination / "seed_academic.py"

        if seed_file.exists():
            run_command(
                [python, "seed_academic.py"],
                destination,
                environment,
            )

        print("\n3/3: Creating the college HOD...")
        run_command(
            [python, "create_admin.py"],
            destination,
            environment,
        )

        print("\n" + "=" * 60)
        print("COLLEGE INSTALLATION PREPARED SUCCESSFULLY")
        print("=" * 60)
        print(f"\nCollege: {college_name}")
        print(f"Installation: {destination}")
        print(f"Database: {instance_dir / 'app.db'}")
        print("\nIMPORTANT:")
        print("- Keep the .env file private.")
        print("- Back up the instance folder.")
        print("- Install the Python dependencies before running the app.")
        print("- This program prepares the installation; it does not publish")
        print("  the college website to the internet.")

    except Exception as error:
        print(f"\nINSTALLATION FAILED: {error}")
        print("\nCheck the error before trying again.")
        print("The partially created folder has been left for inspection.")


if __name__ == "__main__":
    main()
