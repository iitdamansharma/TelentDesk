import argparse
import sqlite3
from getpass import getpass

from email_validator import EmailNotValidError, validate_email

from .auth import hash_password
from .config import Settings
from .db import connect, init_db


def main():
    parser = argparse.ArgumentParser(description='Manage local HRMS accounts.')
    subcommands = parser.add_subparsers(dest='command', required=True)
    create = subcommands.add_parser('create-user', help='Create an HR reviewer account.')
    create.add_argument('email')
    args = parser.parse_args()
    try:
        email = validate_email(args.email, check_deliverability=False).normalized.casefold()
    except EmailNotValidError as exc:
        parser.error(str(exc))
    password = getpass('Password (12–128 characters): ')
    if not 12 <= len(password) <= 128:
        parser.error('Password must have 12–128 characters.')
    if password != getpass('Confirm password: '):
        parser.error('Passwords do not match.')
    path = Settings.load().db_path
    init_db(path)
    try:
        with connect(path) as db:
            db.execute('INSERT INTO hr_users (email, password_hash) VALUES (?, ?)', (email, hash_password(password)))
    except sqlite3.IntegrityError:
        parser.error('An HR account already exists for this email.')
    print(f'Created HR account: {email}')


if __name__ == '__main__':
    main()
