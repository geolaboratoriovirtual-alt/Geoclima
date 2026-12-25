class BackendError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, detail: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class DatabaseUnavailable(BackendError):
    status_code = 503
    code = "database_unavailable"


class ExternalServiceUnavailable(BackendError):
    status_code = 503
    code = "external_service_unavailable"


class InvalidExternalData(BackendError):
    status_code = 502
    code = "invalid_external_data"


class ResourceNotFound(BackendError):
    status_code = 404
    code = "not_found"


class DataUnavailable(BackendError):
    status_code = 409
    code = "data_unavailable"


class SourceNotConfigured(BackendError):
    status_code = 409
    code = "source_not_configured"


class SourceAuthorizationRequired(BackendError):
    status_code = 409
    code = "source_authorization_required"
