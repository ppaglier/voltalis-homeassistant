from datetime import timedelta

# Voltalis leaves the home alone for 6 hours after a stop, according to its user manual. The cooldown is longer on
# purpose: the terms of use ask for a reasonable use of the stop button, so an automation must not be able to
# avoid every load shedding.
STOP_MODULATION_COOLDOWN = timedelta(hours=12)

# A failed stop can be tried again sooner, without flooding the Voltalis API
STOP_MODULATION_RETRY_DELAY = timedelta(minutes=5)
