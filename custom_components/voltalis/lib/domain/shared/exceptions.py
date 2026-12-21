class VoltalisException(Exception):
    """Base Exception for the integration exception"""


class VoltalisAuthenticationException(VoltalisException):
    """Exception that will be thrown when there's some error during the authentification process"""


class VoltalisConnectionException(VoltalisException):
    """Exception that will be thrown when there's some connection error with the API"""


class VoltalisValidationException(VoltalisException):
    """Exception that will be thrown when there's some Validation error during data parsing from the API"""


class VoltalisSiteNotFoundException(VoltalisException):
    """Exception that will be thrown when the account has no site, or no longer has the configured site"""
