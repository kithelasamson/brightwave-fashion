
from flask import Blueprint

# Main application blueprint
main = Blueprint("main", __name__)

# Import route definitions after creating the blueprint
from routes import main_routes
