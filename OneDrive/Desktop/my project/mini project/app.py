from flask import Flask
import database
from student_routes import student_bp
from admin_routes import admin_bp

app = Flask(__name__)
app.secret_key = "super_secret_study_planner_key_2026"

# Ensure Database is initialized and seeded
database.init_db()
database.seed_sample_data_if_empty()

# Register Blueprints
app.register_blueprint(student_bp)
app.register_blueprint(admin_bp)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
