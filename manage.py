import argparse
import subprocess
import sys

from app import app, init_db


def run_command(command):
    print(f"\n$ {' '.join(command)}")
    result = subprocess.run(command)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def run_checks_and_tests():
    run_command([sys.executable, "-m", "py_compile", "app.py"])
    run_command([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"]) 


def main():
    parser = argparse.ArgumentParser(
        description="Single entry-point for running checks, tests, and the Flask app."
    )
    parser.add_argument(
        "command",
        choices=["run", "test", "all"],
        nargs="?",
        default="run",
        help="run: start app | test: run checks+tests | all: run checks+tests then start app",
    )
    args = parser.parse_args()

    if args.command == "test":
        run_checks_and_tests()
        print("\n✅ All checks/tests passed.")
        return

    if args.command == "all":
        run_checks_and_tests()
        print("\n✅ Checks/tests passed. Starting app...")

    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)


if __name__ == "__main__":
    main()
