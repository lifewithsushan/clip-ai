class ClipAIError(Exception):
    pass


class DownloadError(ClipAIError):
    pass


class TranscriptionError(ClipAIError):
    pass


class AnalysisError(ClipAIError):
    pass


class CutError(ClipAIError):
    pass


class PublishError(ClipAIError):
    pass
