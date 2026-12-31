from app.domain.errors import FileValidationError
class StaleCategoryError(Exception):
    pass

def validate_correction(old, request):
    if old != request.expected_category:
        raise StaleCategoryError()
    if old == request.category or len(request.reason.strip()) < 3:
        raise FileValidationError(code="INVALID_CORRECTION", message="Choose a different category and supply a meaningful reason.")
