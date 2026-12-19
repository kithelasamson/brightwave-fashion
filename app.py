from flask import Flask, render_template

from config import Config
from models import db, migrate, csrf
from routes import main, admin_bp, supplier_bp, payment_bp


def create_app(config_class=Config):

    app = Flask(
        __name__,
        instance_relative_config=True
    )

    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Register public and administration routes.
    app.register_blueprint(main)
    app.register_blueprint(admin_bp)
    app.register_blueprint(supplier_bp)
    app.register_blueprint(payment_bp)

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=app.config["DEBUG"]
    )
