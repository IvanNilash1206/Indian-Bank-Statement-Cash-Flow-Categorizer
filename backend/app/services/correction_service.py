"""Correction use-case orchestration."""
from app.repositories.correction_repo import CorrectionRepository, StaleCategoryError

class CorrectionService:
    def __init__(self, session):
        self.repo = CorrectionRepository(session)
    def history(self, statement_id, transaction_id):
        return self.repo.history(statement_id, transaction_id)
    def correct(self, statement_id, transaction_id, request):
        return self.repo.correct(statement_id, transaction_id, request)
