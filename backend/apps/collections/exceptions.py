from django.core.exceptions import ValidationError


class CollectionFailure(ValidationError):
    def __init__(self, reason, message):
        self.reason = reason
        super().__init__(message)
