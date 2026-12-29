from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.advanced import PerformanceRecord


class PerformanceRepository:
    def add(self, session: Session, record: PerformanceRecord) -> None:
        try:
            session.add(record)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

    def summary_for_run(self, session: Session, evaluation_id: str) -> dict[str, object]:
        row = session.execute(
            select(
                func.count(PerformanceRecord.id),
                func.avg(PerformanceRecord.retrieval_seconds),
                func.avg(PerformanceRecord.generation_seconds),
                func.avg(PerformanceRecord.evaluation_seconds),
                func.avg(PerformanceRecord.total_seconds),
                func.avg(PerformanceRecord.input_tokens),
                func.avg(PerformanceRecord.output_tokens),
            ).where(
                PerformanceRecord.evaluation_run_id == evaluation_id,
                PerformanceRecord.event_type == "evaluation",
            )
        ).one()
        return {
            "sample_count": row[0],
            "average_retrieval_seconds": row[1],
            "average_generation_seconds": row[2],
            "average_evaluation_seconds": row[3],
            "average_total_seconds": row[4],
            "average_input_tokens": row[5],
            "average_output_tokens": row[6],
        }


performance_repository = PerformanceRepository()
