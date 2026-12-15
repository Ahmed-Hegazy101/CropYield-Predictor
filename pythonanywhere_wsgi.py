from a2wsgi import ASGIMiddleware

from backend.app.main import app, initialize_application_state


initialize_application_state(app)
application = ASGIMiddleware(app)
