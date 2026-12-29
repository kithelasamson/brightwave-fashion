from flask import Flask, render_template

from config import Config
from models import db, migrate, csrf
from routes import main, admin_bp, supplier_bp, payment_bp, customer_bp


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
    app.register_blueprint(customer_bp)

    from flask import session
    from models import User

    @app.context_processor
    def inject_current_customer():
        customer_id = session.get("customer_user_id")
        customer = db.session.get(User, customer_id) if customer_id else None
        if customer is not None and not customer.is_active:
            session.pop("customer_user_id", None)
            customer = None
        return {"current_customer": customer}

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
