import csv
import io
import json
from pathlib import PurePath
from typing import Protocol
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.evaluation import EvaluationDatasetRecord, EvaluationSample
from app.repositories.evaluation_datasets import EvaluationDatasetRepository
from app.schemas.evaluations import (
    DatasetCreateRequest,
    DatasetUpdateRequest,
    EvaluationSampleCreateRequest,
    EvaluationSampleUpdateRequest,
)
from app.services.evaluations.errors import (
    EvaluationDatasetInUseError,
    EvaluationDatasetNotFoundError,
    EvaluationImportTooLargeError,
    EvaluationSampleNotFoundError,
    InvalidEvaluationDatasetError,
)

IMPORT_FIELDS = {"question", "ground_truth", "expected_context", "metadata"}


class AsyncUpload(Protocol):
    async def read(self, size: int = -1) -> bytes: ...


class EvaluationDatasetService:
    def __init__(
        self,
        repository: EvaluationDatasetRepository | None = None,
    ) -> None:
        self.repository = repository or EvaluationDatasetRepository()

    def create_dataset(
        self,
        session: Session,
        request: DatasetCreateRequest,
    ) -> tuple[EvaluationDatasetRecord, int]:
        dataset = EvaluationDatasetRecord(
            id=str(uuid4()),
            name=request.name,
            description=request.description,
        )
        return self.repository.create(session, dataset), 0

    def list_datasets(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[EvaluationDatasetRecord, int]], int]:
        rows, total = self.repository.list(session, offset=offset, limit=limit)
        return list(rows), total

    def get_dataset(
        self,
        session: Session,
        dataset_id: str,
    ) -> tuple[EvaluationDatasetRecord, int]:
        dataset = self._require_dataset(session, dataset_id)
        _, sample_count = self.repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        return dataset, sample_count

    def update_dataset(
        self,
        session: Session,
        dataset_id: str,
        request: DatasetUpdateRequest,
    ) -> tuple[EvaluationDatasetRecord, int]:
        dataset = self._require_dataset(session, dataset_id)
        changes = request.model_dump(exclude_unset=True)
        updated = self.repository.update(session, dataset, changes)
        _, sample_count = self.repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        return updated, sample_count

    def delete_dataset(self, session: Session, dataset_id: str) -> None:
        dataset = self._require_dataset(session, dataset_id)
        if self.repository.has_runs(session, dataset_id):
            raise EvaluationDatasetInUseError()
        self.repository.delete(session, dataset)

    def add_samples(
        self,
        session: Session,
        dataset_id: str,
        requests: list[EvaluationSampleCreateRequest],
    ) -> list[EvaluationSample]:
        self._require_dataset(session, dataset_id)
        _, total = self.repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        if total + len(requests) > settings.max_evaluation_samples:
            raise InvalidEvaluationDatasetError(
                "The dataset would exceed the configured sample limit."
            )
        samples = [
            EvaluationSample(
                id=str(uuid4()),
                dataset_id=dataset_id,
                question=request.question,
                ground_truth=request.ground_truth,
                expected_context=request.expected_context,
                sample_metadata=request.metadata,
            )
            for request in requests
        ]
        return self.repository.add_samples(session, samples)

    def update_sample(
        self,
        session: Session,
        dataset_id: str,
        sample_id: str,
        request: EvaluationSampleUpdateRequest,
    ) -> EvaluationSample:
        self._require_dataset(session, dataset_id)
        sample = self.repository.get_sample(session, dataset_id, sample_id)
        if sample is None:
            raise EvaluationSampleNotFoundError()
        return self.repository.update_sample(
            session,
            sample,
            request.model_dump(exclude_unset=True),
        )

    def delete_sample(
        self,
        session: Session,
        dataset_id: str,
        sample_id: str,
    ) -> None:
        self._require_dataset(session, dataset_id)
        sample = self.repository.get_sample(session, dataset_id, sample_id)
        if sample is None:
            raise EvaluationSampleNotFoundError()
        self.repository.delete_sample(session, sample)

    def list_samples(
        self,
        session: Session,
        dataset_id: str,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[EvaluationSample], int]:
        self._require_dataset(session, dataset_id)
        samples, total = self.repository.list_samples(
            session,
            dataset_id,
            offset=offset,
            limit=limit,
        )
        return list(samples), total

    async def import_samples(
        self,
        session: Session,
        dataset_id: str,
        filename: str | None,
        stream: AsyncUpload,
    ) -> list[EvaluationSample]:
        self._require_dataset(session, dataset_id)
        max_size = settings.evaluation_import_max_size_mb * 1024 * 1024
        content = await stream.read(max_size + 1)
        if len(content) > max_size:
            raise EvaluationImportTooLargeError()
        extension = PurePath(filename or "").suffix.lower()
        if extension not in {".csv", ".json"}:
            raise InvalidEvaluationDatasetError(
                "Only .csv and .json evaluation imports are supported."
            )
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise InvalidEvaluationDatasetError(
                "The import file must contain UTF-8 text."
            ) from exc
        records = (
            self._parse_csv(text)
            if extension == ".csv"
            else self._parse_json(text)
        )
        validated = self._validate_records(records)
        return self.add_samples(session, dataset_id, validated)

    def _require_dataset(
        self,
        session: Session,
        dataset_id: str,
    ) -> EvaluationDatasetRecord:
        dataset = self.repository.get(session, dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        return dataset

    @staticmethod
    def _parse_csv(text: str) -> list[dict[str, object]]:
        try:
            reader = csv.DictReader(io.StringIO(text, newline=""))
            if reader.fieldnames is None:
                raise InvalidEvaluationDatasetError(
                    "The CSV file must include a header row."
                )
            headers = [header.strip().lower() for header in reader.fieldnames]
            if len(headers) != len(set(headers)) or "question" not in headers:
                raise InvalidEvaluationDatasetError(
                    "The CSV must have unique headers and include question."
                )
            unknown = set(headers) - IMPORT_FIELDS
            if unknown:
                raise InvalidEvaluationDatasetError(
                    "The CSV contains unsupported columns."
                )
            records: list[dict[str, object]] = []
            for row_number, row in enumerate(reader, start=2):
                if row.get(None) is not None:
                    raise InvalidEvaluationDatasetError(
                        f"CSV row {row_number} has more values than its header."
                    )
                if not any(
                    value and value.strip()
                    for key, value in row.items()
                    if key is not None
                ):
                    continue
                record = {
                    header: row.get(original_header)
                    for header, original_header in zip(
                        headers,
                        reader.fieldnames,
                        strict=True,
                    )
                }
                for field in ("expected_context", "metadata"):
                    raw_value = record.get(field)
                    if isinstance(raw_value, str) and raw_value.strip():
                        try:
                            record[field] = json.loads(raw_value)
                        except json.JSONDecodeError as exc:
                            raise InvalidEvaluationDatasetError(
                                f"CSV row {row_number} has invalid JSON in {field}."
                            ) from exc
                    elif field in record and not raw_value:
                        record[field] = None if field == "expected_context" else {}
                records.append(record)
                if len(records) > settings.max_evaluation_samples:
                    raise InvalidEvaluationDatasetError(
                        "The import exceeds the configured sample limit."
                    )
            return records
        except csv.Error as exc:
            raise InvalidEvaluationDatasetError(
                "The CSV file could not be parsed."
            ) from exc

    @staticmethod
    def _parse_json(text: str) -> list[dict[str, object]]:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InvalidEvaluationDatasetError(
                "The JSON file is not valid JSON."
            ) from exc
        if isinstance(payload, dict):
            payload = payload.get("samples")
        if not isinstance(payload, list):
            raise InvalidEvaluationDatasetError(
                "JSON imports must be a sample array or an object with a samples array."
            )
        if any(not isinstance(record, dict) for record in payload):
            raise InvalidEvaluationDatasetError(
                "Each JSON sample must be an object."
            )
        return payload

    @staticmethod
    def _validate_records(
        records: list[dict[str, object]],
    ) -> list[EvaluationSampleCreateRequest]:
        if not records:
            raise InvalidEvaluationDatasetError(
                "The import file contains no evaluation samples."
            )
        if len(records) > settings.max_evaluation_samples:
            raise InvalidEvaluationDatasetError(
                "The import exceeds the configured sample limit."
            )
        validated: list[EvaluationSampleCreateRequest] = []
        for row_number, record in enumerate(records, start=1):
            try:
                validated.append(
                    EvaluationSampleCreateRequest.model_validate(record)
                )
            except ValidationError as exc:
                issue = exc.errors(include_input=False)[0]
                field = ".".join(str(part) for part in issue["loc"])
                raise InvalidEvaluationDatasetError(
                    f"Invalid sample at row {row_number}, field '{field}': "
                    f"{issue['msg']}"
                ) from exc
        return validated


evaluation_dataset_service = EvaluationDatasetService()
