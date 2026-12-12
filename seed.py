import os
from app import create_app, db
from app.models import User

app = create_app()
with app.app_context():
    username = os.environ.get("ADMIN_USERNAME", "admin")
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    if not email or not password or len(password) < 12:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD (at least 12 characters).")
    if User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first():
        raise SystemExit("An account with this username or email already exists.")
    user = User(username=username, email=email, role="admin")
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    print("Admin account created.")
