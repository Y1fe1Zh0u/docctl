"""Error codes and DocctlError exception."""

SESSION_NOT_FOUND = "session_not_found"
SESSION_LOCKED = "session_locked"
REV_MISMATCH = "rev_mismatch"
NODE_NOT_FOUND = "node_not_found"
FILE_NOT_FOUND = "file_not_found"
INVALID_DOCX = "invalid_docx"
SNAPSHOT_NOT_FOUND = "snapshot_not_found"
INDEX_OUT_OF_RANGE = "index_out_of_range"
PERMISSION_DENIED = "permission_denied"
SOURCE_CHANGED = "source_changed"
INVALID_STYLE = "invalid_style"
INVALID_ALIGNMENT = "invalid_alignment"
INVALID_COLOR = "invalid_color"
INVALID_LABEL = "invalid_label"


class DocctlError(Exception):
    def __init__(self, code: str, message: str, **kwargs):
        self.code = code
        self.message = message
        self.extra = kwargs
        super().__init__(message)
