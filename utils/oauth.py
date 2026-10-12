from authlib.integrations.flask_client import OAuth
from utils.logger import app_logger, error_logger


def init_oauth(app):
    """Initialize OAuth with Google provider"""
    oauth = OAuth(app)
    google = None
    try:
        google = oauth.register(
            name='google',
            client_id=app.config.get('GOOGLE_CLIENT_ID') or '',
            client_secret=app.config.get('GOOGLE_CLIENT_SECRET') or '',
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={
                'scope': 'openid email profile'
            }
        )
    except Exception as e:
        error_logger.warning(f"Google OAuth registration warning: {e}")
    
    return oauth, google
