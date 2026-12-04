from rest_framework.throttling import UserRateThrottle


class AnonymityCheckThrottle(UserRateThrottle):

    scope = "anonymity_check"
    rate = "10/min"