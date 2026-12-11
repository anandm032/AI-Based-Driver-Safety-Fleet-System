"""Domain errors raised by services and mapped to HTTP responses by routers."""


class NotFoundError(Exception):
    def __init__(self, entity: str, entity_id: int | str):
        self.entity = entity
        self.entity_id = entity_id
        super().__init__(f"{entity} with id '{entity_id}' was not found")


class ConflictError(Exception):
    """Business-rule conflict (duplicate identity, conflicting assignment...)."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class ValidationError_(Exception):
    """Domain-level validation failure that Pydantic cannot express."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class InvalidTransitionError(Exception):
    """Illegal state-machine transition (e.g. ending a journey never started)."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)
