"""Start the system:  python run.py   then open http://127.0.0.1:5000"""
import os

from app import create_app
from app.db import init_db

app = create_app()

if __name__ == "__main__":
    if not os.path.exists(app.config["DATABASE"]):
        with app.app_context():
            from app.seed import seed
            init_db()
            seed()
            print("New database created with demonstration data.")
    app.run(debug=True)
