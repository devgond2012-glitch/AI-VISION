SUPPORTED_MODEL_PROVIDERS = frozenset({"groq", "gemini"})


def register_blueprints(app):
    """Register all modular Flask route Blueprints on the application."""
    from routes.chat import bp as chat_bp
    from routes.documents import bp as documents_bp
    from routes.intelligence import bp as intelligence_bp
    from routes.live import bp as live_bp
    from routes.media import bp as media_bp
    from routes.memory import bp as memory_bp
    from routes.ml import bp as ml_bp
    from routes.pages import bp as pages_bp
    from routes.search import bp as search_bp
    from routes.voice import bp as voice_bp

    for blueprint in (
        pages_bp,
        memory_bp,
        search_bp,
        documents_bp,
        chat_bp,
        ml_bp,
        media_bp,
        live_bp,
        voice_bp,
        intelligence_bp,
    ):
        app.register_blueprint(blueprint)
