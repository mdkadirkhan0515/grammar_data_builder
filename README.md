
# Grammar Data Builder

A Python Flask application for generating LearningEnData JSON content files and synchronizing Manifest Version 3.

## 1. Project Overview

Grammar Data Builder is designed to:

- Read the Manifest Version 3 configuration.
- Accept one JSON input file at a time.
- Validate uploaded grammar content.
- Detect duplicate content.
- Stage uploaded rows.
- Generate Mixed Batch JSON files.
- Maintain sequential SL IDs.
- Automatically update Manifest records.
- Organize generated files by bucket and Daily Level.

## 2. Technology

- Python 3
- Flask
- HTML5
- CSS3
- JavaScript
- JSON
- Termux (Android)

## 3. Project Structure

```text
grammar_data_builder/
│
├── builder.py
├── manifest.json
├── requirements.txt
├── README.md
├── start.sh
│
├── core/
│   ├── manifest_manager.py
│   ├── json_validator.py
│   ├── batch_manager.py
│   ├── duplicate_checker.py
│   ├── sl_manager.py
│   ├── file_generator.py
│   └── pipeline.py
│
├── staging/
│
├── templates/
│   └── index.html
│
├── static/
│   ├── style.css
│   └── app.js
│
├── data/
│   ├── daily/
│   ├── level_1/
│   ├── level_2/
│   └── level_3/
│
└── logs/
```

## 4. Installation

### Termux

Install Python:

```bash
pkg update
pkg install python
```

Navigate to the project directory:

```bash
cd ~/grammar_data_builder
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Give execution permission:

```bash
chmod +x start.sh
```

Start the application:

```bash
./start.sh
```

Open the browser:

```text
http://127.0.0.1:8765
```

Stop the application:

```text
CTRL + C
```

## 5. Manifest Version 3

The Manifest is the authoritative configuration for the application.

Main sections:

- version
- last_synced_at
- lessons_item
- buckets

The application must preserve the original `lessons_item` records.

The `id` field identifies the grammar item.

The `sl_id` field defines the grammar option ordering.

Do not automatically reorder or replace the original Manifest IDs.

## 6. Available Buckets

### Daily

```text
data/daily/
```

Daily content is organized by Daily Level.

Example:

```text
data/daily/
└── level_101/
    ├── part_1.json
    └── part_2.json
```

### Fixed Levels

```text
data/level_1/
data/level_2/
data/level_3/
```

Example:

```text
data/level_1/
├── part_1.json
└── part_2.json
```

## 7. JSON Input Format

Upload one JSON file at a time.

Example:

```json
{
  "lessons_item_id": 1,
  "data": [
    {
      "col_1_value": "Example 1",
      "col_2_value": "Example 2",
      "col_3_value": "Example 3",
      "source_1_text": "Source 1",
      "source_2_text": "Source 2",
      "source_3_text": "Source 3"
    }
  ]
}
```

### Required Fields

Root:

- `lessons_item_id`
- `data`

Each data row:

- `col_1_value`
- `col_2_value`
- `col_3_value`
- `source_1_text`
- `source_2_text`
- `source_3_text`

All six row fields must contain non-empty strings.

## 8. Upload Workflow

1. Select a bucket.
2. For Daily, select an existing Daily Level or create a new one.
3. Select a Grammar Option.
4. Choose one JSON file.
5. Preview the JSON.
6. Submit the file to Staging.
7. Upload additional grammar files as needed.
8. Review Staging.
9. Generate Mixed Batch.

## 9. Mixed Batch Rules

Only Mixed Batch generation is supported.

Single-Item Batch generation is not supported.

### Level 1, Level 2 and Level 3

A Mixed Batch must contain at least two distinct grammar item IDs.

### Daily

Daily Mixed Batch requires these seven grammar categories:

| Grammar | Manifest ID |
|---|---:|
| Verb | 1 |
| Degree | 2 |
| Vocabulary | 3 |
| Affixes | 4 |
| Number | 10 |
| Gender | 15 |
| Preposition | 18 |

All seven categories must be staged for the same Daily Level before generation.

## 10. Output File Format

Example:

```json
{
  "version": 1,
  "last_synced_at": "2026-12-29T21:00:00+06:00",
  "bucket": "level 1",
  "level_id": 1,
  "file_type": "level 1",
  "path": "data/level_1/part_1.json",
  "count": 2,
  "data": [
    {
      "lessons_item_id": 1,
      "sl_id": 1,
      "col_1_value": "Example 1",
      "col_2_value": "Example 2",
      "col_3_value": "Example 3",
      "source_1_text": "Source 1",
      "source_2_text": "Source 2",
      "source_3_text": "Source 3"
    }
  ]
}
```

## 11. File Splitting

Maximum rows per output file:

```text
MAX_PER_FILE = 100
```

Example:

```text
140 rows

part_1.json = 100 rows
part_2.json = 40 rows
```

Output files are generated sequentially.

## 12. Daily Level IDs

Daily Level IDs start at 101 when no existing Daily Level is present.

The next Daily Level ID is calculated using:

```text
MAX(existing level_id) + 1
```

Existing Daily Level records must be preserved.

## 13. Manifest Synchronization

After successful generation:

1. Generated file records are added to the appropriate Manifest bucket.
2. Daily Level records are maintained.
3. File paths are recorded.
4. File versions are recorded.
5. `last_synced_at` is updated.

The original `lessons_item` data must remain unchanged.

## 14. Important Data Safety

- Keep a backup of `manifest.json`.
- Do not manually modify generated file records while generation is running.
- Do not delete staging files before checking their contents.
- Do not push incomplete output to GitHub.
- Verify generated JSON before production synchronization.

## 15. GitHub Repository

Reference repository:

https://github.com/mdkadirkhan0515/LearningEnData.git

The repository is used as a reference for the LearningEnData data structure.

The local Manifest remains the authoritative configuration for the builder.

GitHub synchronization should only happen after validation and explicit approval.

## 16. Current Development Status

The following components have been created:

- Flask application
- Manifest manager
- JSON validator
- Batch manager
- Duplicate checker
- SL manager
- File generator
- Processing pipeline
- Browser UI
- Responsive stylesheet
- Termux startup script

The application still requires integration testing before being considered production-ready.

Recommended tests:

- Manifest loading
- JSON validation
- Duplicate detection
- Daily Mixed Batch validation
- Fixed Level Mixed Batch validation
- 100-row file splitting
- Sequential SL IDs across multiple generations
- Manifest update consistency
- Failure recovery and file rollback

---

**Project:** Grammar Data Builder  
**Manifest:** Version 3  
**Platform:** Python / Flask / Termux

