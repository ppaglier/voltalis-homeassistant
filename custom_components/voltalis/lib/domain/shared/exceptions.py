from datetime import datetime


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


class VoltalisManualSettingException(VoltalisException):
    """Exception that will be thrown when a device without manual setting is asked to change"""


class VoltalisStopModulationException(VoltalisException):
    """Exception that will be thrown when the load shedding was not stopped, with the date of the next allowed try"""

    def __init__(self, message: str, *, available_at: datetime) -> None:
        super().__init__(message)
        self.available_at = available_at


class VoltalisStopModulationCooldownException(VoltalisStopModulationException):
    """Exception that will be thrown when stopping the load shedding is asked again too early"""
