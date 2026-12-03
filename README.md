<div align="center">

# ByteIt SDKs

**Turn documents into data.** Parse, extract, classify and process documents
with the [ByteIt](https://byteit.ai) API, from the language you already use.

[![PyPI](https://img.shields.io/pypi/v/byteit?label=pypi%20byteit)](https://pypi.org/project/byteit/)
[![Python](https://img.shields.io/pypi/pyversions/byteit)](https://pypi.org/project/byteit/)
[![npm](https://img.shields.io/npm/v/@byteit/sdk?label=npm%20%40byteit%2Fsdk)](https://www.npmjs.com/package/@byteit/sdk)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

[Website](https://byteit.ai) · [Endpoints](ENDPOINTS.md) · [Changelog](CHANGELOG.md) · [Support](mailto:support@byteit.ai)

</div>

## Contents

- [Choose your language](#choose-your-language)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Extract structured data](#extract-structured-data)
- [Jobs](#jobs)
- [Versioning](#versioning)
- [Contributing](#contributing)
- [License](#license)

## Choose your language

| Language | Install | Status | Guide |
|---|---|---|---|
| 🐍 **Python** | `pip install byteit` | ✅ on PyPI, with the `byteit` command line | [python/](python) |
| 🟦 **TypeScript / JavaScript** | `npm install @byteit/sdk` | ✅ on npm | [typescript/](typescript) |
| 🟪 **C# / .NET** | from this repository | 📦 source, tested every release | [dotnet/](dotnet) |
| Java, Go, Ruby, PHP, Swift, Rust | — | 💬 on request | [support@byteit.ai](mailto:support@byteit.ai) |

Every SDK has the same operations under the same names, in its language's
casing. The C# SDK will move to its registry without any API change.

## How it works

Everything runs as a **job**: send a document, follow the job, download the
result. An extract job reads a parsed document and returns JSON in the shape
you describe.

```mermaid
flowchart LR
    doc["📄 invoice.pdf"] -->|"parse_jobs.create"| parse(["Parse job"])
    parse -->|"download_result"| text["📝 Text · Markdown · HTML · JSON"]
    parse -->|"extract_jobs.create<br/>+ your schema"| extract(["Extract job"])
    extract -->|"download_result"| data["🧩 Your JSON"]
```

Each job moves through the same states; poll `jobs.get_status` until it is
`completed` or `failed`:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> pending: create
    pending --> queued
    queued --> processing
    processing --> completed
    processing --> failed
    completed --> [*]: download_result
```

## Quick start

Create an API key in the ByteIt dashboard, then:

```python
import time

from byteit import ByteIt

client = ByteIt(api_key="YOUR_API_KEY")

# 1. Send the document.
with open("invoice.pdf", "rb") as file:
    job = client.parse_jobs.create(file=file).parse_job

# 2. Wait until it is done.
while (status := client.jobs.get_status(id=job.job_id)).processing_status not in ("completed", "failed"):
    time.sleep(2)

# 3. Download the result.
text = b"".join(client.jobs.download_result(id=job.job_id)).decode()
```

Prefer a shell? The Python package installs the `byteit` command:

```bash
export BYTEIT_API_KEY=YOUR_API_KEY
byteit create-parse-job --file invoice.pdf
byteit wait --id JOB_ID
byteit read-job-result --id JOB_ID --output invoice.md
```

## Extract structured data

Describe the data you want as a class (nested objects and lists included) and
get it back as JSON in exactly that shape:

<table>
<tr><th>Your schema</th><th>What you get back</th></tr>
<tr>
<td>

```python
class Address(ExtractionSchema):
    city: str | None = Field(default=None, description="City")
    country: str | None = Field(default=None, description="ISO country code")

class Company(ExtractionSchema):
    name: str | None = Field(default=None, description="Legal name")
    address: Address | None = Field(default=None, description="Postal address")

class LineItem(ExtractionSchema):
    description: str | None = Field(default=None, description="What was sold")
    quantity: float | None = Field(default=None, description="Units")
    unit_price: float | None = Field(default=None, description="Price per unit")

class Invoice(ExtractionSchema):
    number: str | None = Field(default=None, description="Invoice number")
    seller: Company | None = Field(default=None, description="Who issued it")
    items: list[LineItem] = Field(default_factory=list, description="One per line")
    total: float | None = Field(default=None, description="Total amount due")
```

</td>
<td>

```json
{
  "number": "INV-2026-0042",
  "seller": {
    "name": "Acme GmbH",
    "address": {
      "city": "Berlin",
      "country": "DE"
    }
  },
  "items": [
    { "description": "Consulting", "quantity": 10, "unit_price": 95.0 },
    { "description": "Travel", "quantity": 1, "unit_price": 230.0 }
  ],
  "total": 1180.0
}
```

</td>
</tr>
</table>

The [Python guide](python#extract-structured-data) has the full example. In the
other SDKs, pass the same thing as a JSON Schema object.

## Jobs

Create a job with its type's `create` (`parse_jobs`, `extract_jobs`,
`classification_jobs`, `custom_jobs`), then work with it through `jobs`,
whatever its type (names shown in Python):

| Call | What you get |
|---|---|
| `jobs.get(id)` | The job. Its fields depend on its `job_type`. |
| `jobs.list()` | Your jobs of every type, newest first (filter with `job_type`). |
| `jobs.get_status(id)` | Progress while it runs, the error if it failed. |
| `jobs.download_result(id)` | The result: the parsed document, the extracted JSON, the classification JSON, or the custom job's result (`include_extras=True` adds its extra files in one ZIP). |
| `jobs.download_input_file(id)` | The original document. |
| `jobs.update_nickname(id, ...)` | Rename it. |

<details>
<summary><b>Custom jobs</b></summary>

Parse, extract and classification jobs cover most documents. When a need goes
further (a specific document family, output layout or business rule), we build
a custom job for it on the same platform and enable it for your account; you
then run it with `custom_jobs.create` and manage it like any other job. Contact
ByteIt to discuss yours.

</details>

[ENDPOINTS.md](ENDPOINTS.md) lists every operation with its HTTP route and its
exact call in each language.

## Versioning

One version number covers the API, its error codes and every SDK
(`MAJOR.MINOR.PATCH`, see [`VERSION`](VERSION)):

- **minor**: backwards-compatible additions and fixes. Deprecated features keep
  working and are announced in the changelog at least one minor release before
  removal.
- **major**: the only release that may remove or change existing behavior,
  with a migration guide.

## Contributing

These SDKs are generated from the ByteIt API definition, so code changes made
here would be overwritten by the next release. See
[CONTRIBUTING.md](CONTRIBUTING.md) for how to report bugs and request features.

## License

[Apache-2.0](LICENSE)
