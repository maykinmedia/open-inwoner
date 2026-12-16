class MijnAfvalException(Exception):
    pass


class KlantNotFound(MijnAfvalException):
    """The external service has no klant for the given BSN."""
