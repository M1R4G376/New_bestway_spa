DOMAIN = "new_bestway_spa"

CONF_APPID = "appid"
CONF_APPSECRET = "appsecret"
CONF_DEVICE_ID = "device_id"
CONF_PRODUCT_ID = "product_id"
CONF_REGISTRATION_ID = "registration_id"
CONF_VISITOR_ID = "visitor_id"
CONF_CLIENT_ID = "client_id"

# Authentication method stored in the config entry ("legacy" when missing,
# so entries created before account login keep working unchanged)
CONF_AUTH_METHOD = "auth_method"
AUTH_ACCOUNT = "account"
AUTH_LEGACY = "legacy"

CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_REGION = "region"
CONF_PRODUCT_KEY = "product_key"
CONF_MAC = "mac"

CONF_USE_LOCAL_LAN = "use_local_lan"

# Product identifier (shared by the Hydrojet Pro model, not a device ID).
HYDROJET_PRO_PRODUCT_KEY = "3d718ac2d47f45778e591614ced793da"

def supports_local_lan(product_key):
    """Only the validated Hydrojet Pro product may use this byte layout."""
    return isinstance(product_key, str) and product_key.lower() == HYDROJET_PRO_PRODUCT_KEY
