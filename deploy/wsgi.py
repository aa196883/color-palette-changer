"""Production application, mounted beneath its public URL prefix."""
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.wrappers import Response
from app import create_app

flask_app = create_app({'DATA_DIR': '/var/lib/color-palette-changer', 'DEBUG': False, 'TESTING': False})
application = DispatcherMiddleware(Response('Not found', status=404), {
    '/color-palette-changer': flask_app,
})
