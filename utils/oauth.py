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
            api_base_url='https://www.googleapis.com/oauth2/v3/',
            access_token_url='https://oauth2.googleapis.com/token',
            authorize_url='https://accounts.google.com/o/oauth2/v2/auth',
            userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',
            jwks_uri='https://www.googleapis.com/oauth2/v3/certs',
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={
                'scope': 'openid email profile'
            }
        )
    except Exception as e:
        error_logger.warning(f"Google OAuth registration warning: {e}")
    
    return oauth, google
