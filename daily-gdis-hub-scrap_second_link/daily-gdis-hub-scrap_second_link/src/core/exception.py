class AppError(Exception):
    def __init__(self, message: str, *, context: dict | None = None):
        super().__init__(message)
        self.context = context or {}

    def __str__(self):
        if self.context:
            return f"{super().__str__()} | context = {self.context}"
        return super().__str__()


class DataError(AppError):
    pass


class DataLoadError(AppError):
    pass


class DataSaveError(AppError):
    pass
