import csv
import io
import re
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from users.models import Student, Teacher

from .models import (
    AcademicPeriod,
    AcademicYear,
    Enrollment,
    Grade,
    Section,
    Subject,
    TeachingAssignment,
)

MAX_IMPORT_FILE_SIZE = 10 * 1024 * 1024
MAX_IMPORT_ROWS = 5000

IMPORT_ORDER = (
    "academic_year",
    "grade",
    "section",
    "subject",
    "academic_period",
    "student",
    "teacher",
    "enrollment",
    "teaching_assignment",
)

RECORD_TYPE_ALIASES = {
    "academic_years": "academic_year",
    "grades": "grade",
    "sections": "section",
    "subjects": "subject",
    "academic_periods": "academic_period",
    "periods": "academic_period",
    "students": "student",
    "teachers": "teacher",
    "enrollments": "enrollment",
    "teaching_assignments": "teaching_assignment",
}


class ImportFileError(Exception):
    pass


class ImportRowError(Exception):
    pass


def _normalize_header(value):
    return re.sub(r"\s+", "_", str(value or "").strip().lower())


def _normalize_record_type(value):
    record_type = _normalize_header(value)
    return RECORD_TYPE_ALIASES.get(record_type, record_type)


def _headers(values, sheet):
    if not values:
        raise ImportFileError(f"{sheet}: a header row is required.")
    headers = [_normalize_header(value) for value in values]
    if not headers or any(not header for header in headers):
        raise ImportFileError(f"{sheet}: the header row contains an empty column.")
    if len(headers) != len(set(headers)):
        raise ImportFileError(f"{sheet}: the header row contains duplicate columns.")
    return headers


def _record(sheet, row_number, headers, values, record_type=None):
    row_values = dict(zip(headers, values))
    if record_type is None:
        record_type = row_values.get("record_type")
    record = {
        "sheet": sheet,
        "row": row_number,
        "record_type": _normalize_record_type(record_type),
        "data": {
            header: value
            for header, value in row_values.items()
            if header and header != "record_type"
        },
    }
    if len(values) > len(headers) and not _is_empty_row(values[len(headers):]):
        record["parse_error"] = "The row contains values without matching headers."
    return record


def _is_empty_row(values):
    return all(value is None or str(value).strip() == "" for value in values)


def _read_csv(uploaded_file):
    try:
        content = uploaded_file.read().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFileError("CSV files must use UTF-8 encoding.") from exc

    reader = csv.reader(io.StringIO(content))
    try:
        header_row = next(reader, None)
    except csv.Error as exc:
        raise ImportFileError(f"Unable to read CSV headers: {exc}") from exc
    headers = _headers(header_row, "CSV")
    if "record_type" not in headers:
        raise ImportFileError("CSV files must include a record_type column.")

    records = []
    try:
        for row_number, values in enumerate(reader, start=2):
            if _is_empty_row(values):
                continue
            if len(records) >= MAX_IMPORT_ROWS:
                raise ImportFileError(
                    f"Import files cannot contain more than {MAX_IMPORT_ROWS} rows."
                )
            padded_values = list(values) + [None] * max(
                0,
                len(headers) - len(values),
            )
            records.append(
                _record("CSV", row_number, headers, padded_values)
            )
    except csv.Error as exc:
        raise ImportFileError(f"Unable to read CSV rows: {exc}") from exc
    return records


def _read_workbook(uploaded_file):
    try:
        workbook = load_workbook(uploaded_file, read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise ImportFileError("Unable to read the Excel workbook.") from exc

    records = []
    errors = []
    try:
        for worksheet in workbook.worksheets:
            record_type = _normalize_record_type(worksheet.title)
            if record_type not in IMPORT_ORDER:
                errors.append(
                    {
                        "sheet": worksheet.title,
                        "row": 1,
                        "record_type": record_type,
                        "detail": "Unknown worksheet name.",
                    }
                )
                continue

            rows = worksheet.iter_rows(values_only=True)
            header_row = next(rows, None)
            try:
                headers = _headers(header_row, worksheet.title)
            except ImportFileError as exc:
                errors.append(
                    {
                        "sheet": worksheet.title,
                        "row": 1,
                        "record_type": record_type,
                        "detail": str(exc),
                    }
                )
                continue

            for row_number, values in enumerate(rows, start=2):
                if _is_empty_row(values):
                    continue
                if len(records) >= MAX_IMPORT_ROWS:
                    raise ImportFileError(
                        f"Import files cannot contain more than "
                        f"{MAX_IMPORT_ROWS} rows."
                    )
                padded_values = list(values) + [None] * max(
                    0,
                    len(headers) - len(values),
                )
                records.append(
                    _record(
                        worksheet.title,
                        row_number,
                        headers,
                        padded_values,
                        record_type=record_type,
                    )
                )
    finally:
        workbook.close()

    return records, errors


def read_import_file(uploaded_file):
    if uploaded_file.size > MAX_IMPORT_FILE_SIZE:
        raise ImportFileError("Import files cannot exceed 10 MB.")

    extension = Path(uploaded_file.name).suffix.lower()
    if extension == ".csv":
        records = _read_csv(uploaded_file)
        errors = []
    elif extension == ".xlsx":
        records, errors = _read_workbook(uploaded_file)
    else:
        raise ImportFileError("Only .csv and .xlsx files are supported.")

    if not records and not errors:
        raise ImportFileError("The import file does not contain any data rows.")

    order = {record_type: index for index, record_type in enumerate(IMPORT_ORDER)}
    records.sort(key=lambda item: order.get(item["record_type"], len(order)))
    return records, errors


def _required_text(data, field):
    value = data.get(field)
    if value is None or str(value).strip() == "":
        raise ImportRowError(f"{field} is required.")
    return str(value).strip()


def _integer(value, field):
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ImportRowError(f"{field} must be an integer.") from exc
    if isinstance(value, float) and not value.is_integer():
        raise ImportRowError(f"{field} must be an integer.")
    return result


def _date(value, field):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        raw_value = value.strip()
        for date_format in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(raw_value, date_format).date()
            except ValueError:
                continue
    raise ImportRowError(
        f"{field} must be a valid date (YYYY-MM-DD or DD/MM/YYYY)."
    )


def _boolean(value, field, default=None):
    if value is None or str(value).strip() == "":
        if default is not None:
            return default
        raise ImportRowError(f"{field} is required.")
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    normalized = str(value).strip().lower()
    if normalized in ("true", "1", "yes", "y", "si", "sí"):
        return True
    if normalized in ("false", "0", "no", "n"):
        return False
    raise ImportRowError(f"{field} must be a boolean value.")


def _choice(value, field, choices, aliases=None, default=None):
    if value is None or str(value).strip() == "":
        if default is not None:
            return default
        raise ImportRowError(f"{field} is required.")
    normalized = str(value).strip().lower()
    normalized = (aliases or {}).get(normalized, normalized)
    allowed_values = {choice[0] for choice in choices}
    if normalized not in allowed_values:
        raise ImportRowError(
            f"{field} must be one of: {', '.join(sorted(allowed_values))}."
        )
    return normalized


def _get_reference(model, field, value, description):
    try:
        return model.objects.get(**{field: value})
    except model.DoesNotExist as exc:
        raise ImportRowError(f"No {description} matches '{value}'.") from exc


def _get_section(grade, name):
    try:
        return Section.objects.get(grade=grade, name=name)
    except Section.DoesNotExist as exc:
        raise ImportRowError(
            f"No section '{name}' exists in grade {grade.level}."
        ) from exc


def _upsert(model, lookup, values):
    instance = model.objects.filter(**lookup).first()
    created = instance is None
    if created:
        instance = model(**lookup)
        if isinstance(instance, (Student, Teacher)):
            instance.set_unusable_password()
    for field, value in values.items():
        setattr(instance, field, value)
    instance.full_clean()
    instance.save()
    return ("created" if created else "updated"), instance


def _import_record(record_type, data):
    if record_type == "academic_year":
        name = _required_text(data, "name")
        values = {
            "start_date": _date(data.get("start_date"), "start_date"),
            "end_date": _date(data.get("end_date"), "end_date"),
        }
        return _upsert(AcademicYear, {"name": name}, values)

    if record_type == "grade":
        level = _integer(data.get("level"), "level")
        values = {"name": _required_text(data, "name")}
        return _upsert(Grade, {"level": level}, values)

    if record_type == "section":
        grade_level = _integer(data.get("grade_level"), "grade_level")
        grade = _get_reference(Grade, "level", grade_level, "grade")
        name = _required_text(data, "name")
        return _upsert(Section, {"grade": grade, "name": name}, {})

    if record_type == "subject":
        grade_level = _integer(data.get("grade_level"), "grade_level")
        grade = _get_reference(Grade, "level", grade_level, "grade")
        code = _required_text(data, "code")
        values = {"grade": grade, "name": _required_text(data, "name")}
        return _upsert(Subject, {"code": code}, values)

    if record_type == "academic_period":
        year_name = _required_text(data, "academic_year")
        academic_year = _get_reference(
            AcademicYear,
            "name",
            year_name,
            "academic year",
        )
        number = _integer(data.get("number"), "number")
        values = {
            "start_date": _date(data.get("start_date"), "start_date"),
            "end_date": _date(data.get("end_date"), "end_date"),
        }
        return _upsert(
            AcademicPeriod,
            {"academic_year": academic_year, "number": number},
            values,
        )

    if record_type == "student":
        identification_code = _required_text(data, "identification_code")
        values = {
            "username": _required_text(data, "username"),
            "first_name": _required_text(data, "first_name"),
            "last_name": _required_text(data, "last_name"),
            "date_of_birth": _date(data.get("date_of_birth"), "date_of_birth"),
            "status": _choice(
                data.get("status"),
                "status",
                Student.Status.choices,
                aliases={
                    "activo": Student.Status.ACTIVE,
                    "inactivo": Student.Status.INACTIVE,
                    "retirado": Student.Status.WITHDRAWN,
                    "withdrawn": Student.Status.WITHDRAWN,
                },
                default=Student.Status.ACTIVE,
            ),
        }
        return _upsert(
            Student,
            {"identification_code": identification_code},
            values,
        )

    if record_type == "teacher":
        identification_code = _required_text(data, "identification_code")
        values = {
            "username": _required_text(data, "username"),
            "first_name": _required_text(data, "first_name"),
            "last_name": _required_text(data, "last_name"),
            "date_of_birth": _date(data.get("date_of_birth"), "date_of_birth"),
            "specialty": _required_text(data, "specialty"),
            "is_active": _boolean(data.get("is_active"), "is_active", default=True),
        }
        return _upsert(
            Teacher,
            {"identification_code": identification_code},
            values,
        )

    if record_type == "enrollment":
        student_code = _required_text(data, "student_code")
        student = _get_reference(
            Student,
            "identification_code",
            student_code,
            "student",
        )
        year_name = _required_text(data, "academic_year")
        academic_year = _get_reference(
            AcademicYear,
            "name",
            year_name,
            "academic year",
        )
        grade_level = _integer(data.get("grade_level"), "grade_level")
        grade = _get_reference(Grade, "level", grade_level, "grade")
        section_name = _required_text(data, "section")
        section = _get_section(grade, section_name)
        enrollment_status = _choice(
            data.get("status"),
            "status",
            Enrollment.Status.choices,
            aliases={
                "activo": Enrollment.Status.ACTIVE,
                "retirado": Enrollment.Status.WITHDRAWN,
            },
            default=Enrollment.Status.ACTIVE,
        )
        return _upsert(
            Enrollment,
            {
                "student": student,
                "academic_year": academic_year,
                "section": section,
                "status": enrollment_status,
            },
            {},
        )

    if record_type == "teaching_assignment":
        teacher_code = _required_text(data, "teacher_code")
        teacher = _get_reference(
            Teacher,
            "identification_code",
            teacher_code,
            "teacher",
        )
        subject_code = _required_text(data, "subject_code")
        subject = _get_reference(Subject, "code", subject_code, "subject")
        year_name = _required_text(data, "academic_year")
        academic_year = _get_reference(
            AcademicYear,
            "name",
            year_name,
            "academic year",
        )
        grade_level = _integer(data.get("grade_level"), "grade_level")
        grade = _get_reference(Grade, "level", grade_level, "grade")
        section_name = _required_text(data, "section")
        section = _get_section(grade, section_name)
        return _upsert(
            TeachingAssignment,
            {
                "subject": subject,
                "section": section,
                "academic_year": academic_year,
            },
            {"teacher": teacher},
        )

    raise ImportRowError(f"Unknown record_type '{record_type}'.")


def _validation_detail(error):
    if hasattr(error, "message_dict"):
        return error.message_dict
    return error.messages


def import_records(records, initial_errors=None):
    summary = {
        "created": 0,
        "updated": 0,
        "failed": len(initial_errors or []),
        "results": [],
        "errors": list(initial_errors or []),
    }

    for record in records:
        try:
            with transaction.atomic():
                if record.get("parse_error"):
                    raise ImportRowError(record["parse_error"])
                action, instance = _import_record(
                    record["record_type"],
                    record["data"],
                )
        except DjangoValidationError as exc:
            error_detail = _validation_detail(exc)
        except IntegrityError:
            error_detail = "The row conflicts with a database constraint."
        except ImportRowError as exc:
            error_detail = str(exc)
        except (TypeError, ValueError) as exc:
            error_detail = str(exc)
        else:
            summary[action] += 1
            summary["results"].append(
                {
                    "sheet": record["sheet"],
                    "row": record["row"],
                    "record_type": record["record_type"],
                    "action": action,
                    "id": instance.pk,
                }
            )
            continue

        summary["failed"] += 1
        summary["errors"].append(
            {
                "sheet": record["sheet"],
                "row": record["row"],
                "record_type": record["record_type"],
                "detail": error_detail,
            }
        )

    return summary
