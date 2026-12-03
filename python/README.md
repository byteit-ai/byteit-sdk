# ByteIt SDK for Python

[![pypi](https://img.shields.io/pypi/v/byteit)](https://pypi.org/project/byteit/)

The official ByteIt SDK: parse documents, extract structured data with a JSON schema, classify and split documents, and track every job — with typed models, typed errors, automatic retries and timeouts.

## Contents

- [Installation](#installation)
- [Quick start](#quick-start)
- [Extract structured data](#extract-structured-data)
- [Command line](#command-line)
- [Endpoints](#endpoints)
- [Jobs, results and errors](#jobs-results-and-errors)
- [Errors, retries and timeouts](#errors-retries-and-timeouts)
- [Migrating from 1.x](#migrating-from-1x)
- [Contributing](#contributing)

## Installation

```sh
pip install byteit
```

## Quick start

Three steps, the same for every job type: **send** the document,
**wait** for the job, **download** the result.

```python
import time

from byteit import ByteIt

client = ByteIt(api_key="YOUR_API_KEY")


def wait_until_done(job_id: str) -> None:
    """Poll the job until it is completed; raise if it failed."""
    status = client.jobs.get_status(id=job_id)
    while status.processing_status not in ("completed", "failed"):
        time.sleep(2)
        status = client.jobs.get_status(id=job_id)
    if status.processing_status == "failed":
        raise RuntimeError(f"Job {job_id} failed: {status.message}")


# 1. Send the document.
with open("invoice.pdf", "rb") as file:
    parse_job = client.parse_jobs.create(file=file).parse_job

# 2. Wait for the job.
wait_until_done(parse_job.job_id)

# 3. Download the result (text by default; see `output_format`).
text = b"".join(client.jobs.download_result(id=parse_job.job_id)).decode()
print(text)
```

> [!TIP]
> One `file` gives `parse_job`; several `files` give `parse_jobs`, one
> job per file. A `file` can be an open file, `bytes` or a
> `(filename, bytes)` tuple. `AsyncByteIt` has the same methods for
> asyncio (`await client.jobs.get_status(id=...)`).

## Extract structured data

Describe the data you want as a class and ByteIt fills it from the
document. Classes can **nest** (an address inside a company inside an
invoice) and fields can be **lists** of objects (one entry per invoice
line).

```python
import json

from byteit import ExtractionSchema
from pydantic import Field


class Address(ExtractionSchema):
    street: str | None = Field(default=None, description="Street and number")
    city: str | None = Field(default=None, description="City")
    country: str | None = Field(default=None, description="Country, ISO 3166 code")


class Company(ExtractionSchema):
    name: str | None = Field(default=None, description="Legal name")
    vat_id: str | None = Field(default=None, description="VAT number")
    address: Address | None = Field(default=None, description="Postal address")


class LineItem(ExtractionSchema):
    description: str | None = Field(default=None, description="What was sold")
    quantity: float | None = Field(default=None, description="Number of units")
    unit_price: float | None = Field(default=None, description="Price per unit")


class Invoice(ExtractionSchema):
    number: str | None = Field(default=None, description="Invoice number")
    issue_date: str | None = Field(default=None, description="Issue date, YYYY-MM-DD")
    seller: Company | None = Field(default=None, description="Who issued the invoice")
    buyer: Company | None = Field(default=None, description="Who pays it")
    items: list[LineItem] = Field(default_factory=list, description="One per line")
    total: float | None = Field(default=None, description="Total amount due")
    currency: str | None = Field(default=None, description="ISO 4217 code")


# Extract from the parse job of the Quick start.
extract_job = client.extract_jobs.create(
    parse_job_id=parse_job.job_id, schema=Invoice.build_api_schema()
).extract_job
wait_until_done(extract_job.job_id)

# The result is JSON in the shape of your class: read it back typed.
data = json.loads(b"".join(client.jobs.download_result(id=extract_job.job_id)))
invoice = Invoice.model_validate(data)
print(invoice.seller.address.city, invoice.total)  # Berlin 1180.0
```

<details>
<summary>Example result</summary>

```json
{
  "number": "INV-2026-0042",
  "issue_date": "2026-11-02",
  "seller": {
    "name": "Acme GmbH",
    "vat_id": "DE123456789",
    "address": { "street": "Hauptstr. 1", "city": "Berlin", "country": "DE" }
  },
  "buyer": {
    "name": "Globex Ltd",
    "vat_id": null,
    "address": { "street": "1 King St", "city": "London", "country": "GB" }
  },
  "items": [
    { "description": "Consulting", "quantity": 10, "unit_price": 95.0 },
    { "description": "Travel", "quantity": 1, "unit_price": 230.0 }
  ],
  "total": 1180.0,
  "currency": "EUR"
}
```

</details>

**Tips for good results**

| Do | Why |
|---|---|
| Make every field optional (`str \| None = None`) | A value missing from the document comes back as `null` instead of a guess. |
| Write a clear `description` | It is what ByteIt reads to find the value: say the format you want (`YYYY-MM-DD`, ISO codes). |
| Use a list of objects for repeated rows | Line items, people, periods: one object per row keeps the fields of a row together. |
| Reuse a schema | Save it once with `client.schemas.create(name=..., schema_json=Invoice.build_api_schema())`. |

`Invoice.build_api_schema()` is a plain JSON Schema dict. Save it with
`json.dump` to use the same schema from the command line
(`--schema @invoice_schema.json`) or another SDK.

## Command line

`pip install byteit` also installs the `byteit` command: every API
operation from a shell, a script or an AI agent.

```bash
export BYTEIT_API_KEY=YOUR_API_KEY

byteit create-parse-job --file invoice.pdf          # prints the new job
byteit wait --id JOB_ID                              # until completed or failed
byteit read-job-result --id JOB_ID --output invoice.md
byteit create-extract-job --parse-job-id JOB_ID --schema @invoice_schema.json
```

| Command | Does |
|---|---|
| `create-parse-job`, `create-extract-job`, `create-classification-job` | Start a job (prints it as JSON). |
| `wait --id JOB_ID [--timeout 600]` | Polls with backoff (1 s up to 10 s) until the job is done. |
| `read-job-status`, `read-job`, `read-jobs` | Follow and list jobs. |
| `read-job-result --id JOB_ID [--output FILE]` | Download the result (`--output` for binary formats). |
| `byteit --help`, `byteit COMMAND --help` | Every command and its options. |

Keep the key in `BYTEIT_API_KEY` rather than passing `--api-key`: a flag
stays in your shell history and is visible to other users in the process
list. JSON options take inline JSON or `@file.json`. Each command is one
request; a rate-limited (429) request is retried up to three times, after
the wait the API asks for.

| Exit code | Meaning |
|---|---|
| `0` | Success |
| `1` | API error, or the job failed |
| `2` | Wrong usage (missing key, option or file) |
| `3` | `wait` timed out |

## Endpoints

One example per operation; each uses the `client` from the Quick start.
Every parameter and response field: [reference.md](https://github.com/byteit-ai/byteit-sdk/blob/main/python/reference.md).
Every HTTP route: [ENDPOINTS.md](https://github.com/byteit-ai/byteit-sdk/blob/main/python/ENDPOINTS.md).

### Parse jobs

**Create parse job** → `CreateParseJobResponse`

```python
with open("invoice.pdf", "rb") as file:
    client.parse_jobs.create(file=file, nickname="invoice-march", output_format="md")
```

### Extract jobs

**Create extract job** → `CreateExtractJobResponse`

```python
client.extract_jobs.create(
    parse_job_id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
    schema={
        "type": "object",
        "properties": {"invoice_number": {"type": "string", "description": "Invoice number"}, "total": {"type": "string", "description": "Total amount due"}}
    },
    extraction_complexity="medium",
)
```

### Classification jobs

**Create classification job** → `CreateClassificationJobResponse`

```python
from byteit import ClassificationClassEntryRequest

with open("inbox.pdf", "rb") as file:
    client.classification_jobs.create(
        file=file,
        classes=[
            ClassificationClassEntryRequest(
                label="invoice", description="A bill requesting payment"
            ),
            ClassificationClassEntryRequest(
                label="contract", description="A signed agreement between parties"
            ),
        ],
        nickname="inbox-batch",
    )
```

### Custom jobs

**Create custom job** → `CreateCustomJobResponse`

```python
with open("invoice-1.pdf", "rb") as first, open("invoice-2.pdf", "rb") as second:
    client.custom_jobs.create(
        files=[first, second],
        user_prompt="Extract every line item with its VAT rate.",
        nickname="supplier-invoices",
    )
```

### Jobs

**List jobs** → `ReadJobsListResponse`

```python
client.jobs.list(
    job_type="parse",
    limit=20,
)
```

**Get job** → `Job`

```python
client.jobs.get(
    id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
)
```

**Update job nickname** → `Job`

```python
client.jobs.update_nickname(
    id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
    nickname="invoice-march-final",
)
```

**Download job input file** → `typing.Iterator[bytes]`

```python
client.jobs.download_input_file(
    id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
)
```

**Download job result** → `typing.Iterator[bytes]`

```python
client.jobs.download_result(
    id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
)
```

**Get job processing status with progress** → `ReadJobStatusResponse`

```python
client.jobs.get_status(
    id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b",
)
```

### Schemas

**List saved schemas** → `ReadSavedSchemasListResponse`

```python
client.schemas.list()
```

**Save schema** → `ReadSavedSchemaResponse`

```python
client.schemas.create(
    name="invoice",
    schema_json={
        "type": "object",
        "properties": {"invoice_number": {"type": "string", "description": "Invoice number"}, "total": {"type": "string", "description": "Total amount due"}}
    },
)
```

**Get saved schema** → `ReadSavedSchemaResponse`

```python
client.schemas.get(
    name="invoice",
)
```

**Delete saved schema**

```python
client.schemas.delete(
    name="invoice",
)
```

### Document classes

**List document classes** → `ReadDocumentClassesListResponse`

```python
client.document_classes.list()
```

**Create document class** → `ReadDocumentClassResponse`

```python
client.document_classes.create(
    label="invoice",
    description="A bill requesting payment",
)
```

**Get document class** → `ReadDocumentClassResponse`

```python
client.document_classes.get(
    id="2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e",
)
```

**Update document class** → `ReadDocumentClassResponse`

```python
client.document_classes.update(
    id="2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e",
    description="A bill or invoice requesting payment",
)
```

**Delete document class**

```python
client.document_classes.delete(
    id="2b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e",
)
```

## Jobs, results and errors

### Lifecycle

Every job runs the same way, whatever its type: create it, follow it with `client.jobs.get_status()` until its `processing_status` is `completed` or `failed`, then download the result with `client.jobs.download_result()`. `client.jobs.get()` returns the whole job.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> pending: create
    pending --> queued
    queued --> processing
    processing --> completed
    processing --> failed
    completed --> [*]: client.jobs.download_result()
```

`processing_status`: Where the job is in its lifecycle: `pending` (received, being inspected), `queued` (accepted, waiting to be processed), `processing`, `completed` (the result can be downloaded) or `failed` (the job's `error` and `error_code` say why). `completed` and `failed` are final.

### Results

Download the result of a completed job; what you get depends on its `job_type`:

- `parse`: the parsed document (in `output_format` when given);
- `extract`: JSON shaped by your extraction schema;
- `classification`: JSON with the `document_class` and the classified `pages`;
- `custom`: the custom job's result, or with `include_extras` one ZIP with the result and its extra files under `extras/`.

Responds with 409 while the job is still processing.

### Uploads

Accepted file types: `pdf`, `doc`, `docx`, `odt`, `rtf`, `txt`, `md`, `html`, `xlsx`, `xls`, `pptx`, `jpeg`, `jpg`, `png`, `tiff`, `bmp`, `json`, `xml`.
A document can have up to 250 pages; a longer one is rejected.
An upload request carries up to 50 MB in total and, for operations that take `files`, up to 25 files; a larger upload fails with `FILE_TOO_LARGE` (HTTP 413).

### Job fields

`client.jobs.get()` and `client.jobs.list()` return a job of one of these types, told apart by `job_type`. Fields use the API's names.

Every job has:

| Field | Type | Description |
|---|---|---|
| `job_id` | string | Unique job identifier. |
| `nickname` | string, nullable | Display name you gave the job. |
| `processing_status` | one of `pending`, `processing`, `completed`, `failed`, `queued` | Where the job is in its lifecycle: `pending` (received, being inspected), `queued` (accepted, waiting to be processed), `processing`, `completed` (the result can be downloaded) or `failed` (the job's `error` and `error_code` say why). `completed` and `failed` are final. |
| `created_at` | date-time, nullable | When the job was created. |
| `updated_at` | date-time, nullable | When the job last changed. |
| `processing_time_seconds` | double, nullable | Time the job took to process, once it has finished. |
| `credits_cost` | double | Credits charged for the job. |
| `error` | string, nullable | Why the job failed, when it did. |
| `error_code` | string, nullable | Stable error code of a failed job, from the same vocabulary as API errors. |
| `file_name` | string, nullable | Name of the uploaded file, when the job has one. |
| `page_count` | integer, nullable | Pages in the document, once it has been inspected. |

`job_type` `parse` adds:

| Field | Type | Description |
|---|---|---|
| `file_size` | integer, nullable | Size of the document in bytes. |
| `output_format` | string, nullable | Format of the parsed result. |
| `processing_options` | ProcessingOptions, nullable | Options the document was parsed with. |
| `input_connector` | string, nullable | Where the document came from: `localfile` (uploaded) or `s3`. |
| `output_connector` | string, nullable | Where the result is delivered: `localfile` (download) or `s3`. |
| `billable_unit` | string, nullable | Unit the job is billed in: `page`, `char`, `cell` or `pixel`. |
| `billable_quantity` | integer, nullable | Quantity billed, in `billable_unit`. |

`job_type` `extract` adds:

| Field | Type | Description |
|---|---|---|
| `input_job_id` | string, nullable | The parse job this extraction reads from. |
| `extraction_schema` | object | JSON schema that was applied. |
| `extraction_complexity` | one of `low`, `medium`, `high` | Complexity level the extraction ran with. |
| `billable_unit` | string, nullable | Unit the job is billed in: `page`, `char`, `cell` or `pixel`. |
| `billable_quantity` | integer, nullable | Quantity billed, in `billable_unit`. |

`job_type` `classification` adds:

| Field | Type | Description |
|---|---|---|
| `document_class` | string, nullable | Majority page label for the document, or 'mixed' when the vote ties. |

`job_type` `custom` adds:

| Field | Type | Description |
|---|---|---|
| `extraction_schema` | object, nullable | JSON schema the job extracted with, when it extracts data. |
| `user_prompt` | string, nullable | Instructions you gave the job. |
| `file_names` | list of string | Names of the uploaded files, in upload order. |
| `total_page_count` | integer, nullable | Pages across all uploaded files. |
| `document_types` | list of string, nullable | File type of each uploaded file, in upload order. |
| `has_extras` | boolean | Whether an extras ZIP can be downloaded. |

`job_type` `validation` adds:

| Field | Type | Description |
|---|---|---|
| `input_job_ids` | list of string | The jobs whose results the rules read, in no particular order. |
| `rules` | list of object | The rules that were evaluated, in their JSON form. |

`job_type` `reconciliation` adds:

| Field | Type | Description |
|---|---|---|
| `documents` | list of ReconciliationDocument | The named documents the rules compare, in request order. |
| `rules` | list of object | The rules that were evaluated, in their JSON form. |

### Error codes

A failed request raises the error for its HTTP status (see *Errors, retries and timeouts*), and its body's `code` is one of these. A failed job reports the same codes in `error_code`. 5xx errors are temporary: retry later.

| Code | HTTP | Message |
|---|---|---|
| `INTERNAL_SERVER_ERROR` | 500 | An unexpected error occurred. Please try again later. |
| `SERVICE_UNAVAILABLE` | 503 | The service is temporarily unavailable. Please try again later. |
| `EXTRACT_JOB_NOT_FOUND` | 404 | Extract job not found. |
| `JOB_NOT_FOUND` | 404 | Job not found or access denied. |
| `MISSING_REQUIRED_FIELD` | 400 | A required field is missing. |
| `INVALID_VALUE` | 422 | The provided value is invalid. |
| `STATE_CONFLICT` | 409 | The operation conflicts with the current state. |
| `JOB_ALREADY_FINALIZED` | 409 | This job has already been processed. |
| `REFUND_DESTINATION_MISSING` | 400 | We couldn't refund the credits automatically; we'll reconcile this. |
| `EMPTY_MODEL_RESPONSE` | 500 | The document could not be processed because no data was returned. |
| `MALFORMED_MODEL_RESPONSE` | 500 | The document could not be processed due to an invalid response. |
| `MODEL_PROCESSING_ERROR` | 500 | The document could not be processed. Please try again. |
| `PDF_PASSWORD_PROTECTED` | 400 | The uploaded file is password protected and could not be processed. Please remove the password and try again. |
| `PDF_NOT_VALID` | 400 | The uploaded file is not a valid PDF and could not be processed. The file appears to be corrupted or truncated; please check the file and try again. |
| `PDF_TRUNCATED` | 400 | The uploaded file is truncated and could not be processed. The file appears to be corrupted; please upload the complete file and try again. |
| `PDF_CORRUPTED` | 400 | The uploaded file is corrupted and could not be processed. The file appears to be damaged or truncated; please check the file and try again. |
| `IMAGE_CORRUPTED` | 400 | The uploaded image is corrupted and could not be processed. The image appears to be damaged or truncated; please check the file and try again. |
| `UNSUPPORTED_FILE_TYPE` | 400 | Unsupported file type. |
| `FILE_TOO_LARGE` | 413 | The upload exceeds the maximum request size. |
| `UNSUPPORTED_OFFICE_TYPE` | 400 | Unsupported Office file type. |
| `UNSUPPORTED_SPREADSHEET` | 400 | Spreadsheet files (.xlsx, .xls) are not supported for CV extraction. |
| `NO_TEXT_EXTRACTED` | 400 | No text could be extracted from the uploaded `{file_type}` document. |
| `RTF_NOT_VALID` | 400 | The uploaded file is not a valid RTF document. |
| `ARCHIVE_INVALID` | 400 | The uploaded file is not a valid archive. |
| `ARCHIVE_EMPTY` | 400 | The uploaded document appears to be an empty or invalid archive. |
| `RESOURCE_NOT_FOUND` | 404 | The requested resource was not found. |
| `RESULT_EXPIRED` | 410 | The requested result has expired and is no longer available. |
| `UNAUTHORIZED` | 401 | Authentication is required to perform this action. |
| `FORBIDDEN` | 403 | You do not have permission to perform this action. |
| `INSUFFICIENT_CREDITS` | 409 | You do not have enough credits for this operation. |
| `AUTO_TOP_UP_TARGET_TOO_LOW` | 422 | target_balance must be above threshold (`{threshold}`). |
| `AUTO_TOP_UP_LIMIT_TOO_LOW` | 422 | monthly_limit must be at least `{minimum}` credits (the minimum purchase). |
| `UPSTREAM_ERROR` | 502 | A dependency failed to process the request. Please try again later. |

## Errors, retries and timeouts

A failed request raises an `ApiError`; `byteit.errors` has one subclass
per status (`NotFoundError`, `TooManyRequestsError`, ...). Its `body`
holds a stable error `code`, a `message` and the `request_id` to quote
to support.

```python
from byteit.core.api_error import ApiError
from byteit.errors import NotFoundError

try:
    client.jobs.get(id="3f9a1c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b")
except NotFoundError:
    ...
except ApiError as error:
    print(error.status_code, error.body)
```

Requests are retried twice, with exponential backoff, on 408, 429 and
5xx responses, and time out after 60 seconds. Change both for the
client or for one call:

```python
client = ByteIt(api_key="YOUR_API_KEY", max_retries=3, timeout=120.0)
client.jobs.list(request_options={"max_retries": 0, "timeout": 30})
```

## Migrating from 1.x

Version 2.0 replaces `ByteITClient` with `ByteIt` / `AsyncByteIt`.
`ExtractionSchema` is unchanged and produces exactly the same schemas.
There are no blocking calls any more: create a job, poll
`client.jobs.get_status` and download its result (see the Quick start).

| 1.x | 2.x |
|---|---|
| `ByteITClient(api_key=...)` | `ByteIt(api_key=...)` |
| `client.parse(path)` | `client.parse_jobs.create(file=open(path, "rb"))`, poll, `client.jobs.download_result(id)` |
| `client.parse_async(path)` | `client.parse_jobs.create(file=...)` |
| `client.get_job_status(id)` | `client.jobs.get_status(id)` |
| `client.get_parse_jobs()` | `client.jobs.list(job_type="parse")` |
| `client.get_parse_job_details(id)` | `client.jobs.get(id)` |
| `client.get_parse_job_result(id)` | `client.jobs.download_result(id)` |
| `client.extract(parse_job_id, Schema)` | `client.extract_jobs.create(parse_job_id=..., schema=Schema.build_api_schema())`, poll, `client.jobs.download_result(id)` |
| `client.extract_async(...)` | `client.extract_jobs.create(...)` |
| `client.get_extract_jobs()` | `client.jobs.list(job_type="extract")` |
| `client.get_extract_job_result(id)` | `client.jobs.download_result(id)` |
| `client.save_schema(name, schema)` | `client.schemas.create(name=..., schema_json=...)` |
| `client.get_saved_schemas()` | `client.schemas.list().schemas` |
| `client.get_saved_schema(name)` | `client.schemas.get(name)` |
| `client.delete_saved_schema(name)` | `client.schemas.delete(name)` |
| `client.custom_job_async(...)` | `client.custom_jobs.create(...)` |
| `client.get_custom_jobs()` | `client.jobs.list(job_type="custom")` |
| `client.get_custom_job_result(id)` | `client.jobs.download_result(id)` |
| `ByteITError` and subclasses | `byteit.core.api_error.ApiError` and the typed errors in `byteit.errors` |

## Contributing

This library is generated from the ByteIt API definition, so changes made here would be overwritten by the next release. To report a bug or request a feature, open an issue (see the repository's CONTRIBUTING.md).
