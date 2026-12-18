class ToolError(Exception):
    def __init__(self, message, code="operation_failed", details=None):
        super().__init__(message)
        self.code, self.details = code, details

class ProtocolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
