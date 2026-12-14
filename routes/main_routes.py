
from flask import render_template, jsonify

from routes import main


@main.route("/")
def home():
    return render_template("index.html")


@main.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "application": "BrightWave Fashion"
    }), 200


@main.route("/about")
def about():
    return render_template("about.html")

