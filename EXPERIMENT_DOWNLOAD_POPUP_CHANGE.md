# Saved experiments: WP3 export download popup

## Requested change

On the **Experiments** page, clicking an experiment name in **Saved experiments** now opens a modal containing exactly three WP3 export download choices:

- `runs.json`
- `runs.jsonl`
- `export_manifest.json`

The original long experiment detail page is no longer opened by that click. Existing detail URLs and run detail routes remain unchanged for other workflows, including the redirect after a new run is started.

The three links still use the existing backend `/experiments/<id>/files/wp3/<filename>` download route. Nothing about the log generation, scoring, or stored experiment records has changed.

An export that is not yet present is shown as disabled rather than pointing to a missing file. The native dialog supports keyboard focus, Escape to dismiss, and a Close button. Without browser dialog support, the experiment link retains its original detail-page fallback.

## Changed files

- `templates/wp4_home.html` — clickable experiment links and the download dialog
- `wp4/web.py` — passes actual export-file availability for each saved experiment
- `static/wp4_experiment_downloads.js` — popup behaviour, existing file links, and missing-file handling
- `static/wp4.css` — popup and download-button styling
- `tests/test_wp4_download_popup_template.py` — rendered template and three-URL checks
- `tests/test_wp4_download_popup.cjs` — click, URL, missing-file and Close checks

## Checks performed

- `node tests/test_wp4_download_popup.cjs` — passed
- `python -m pytest -q tests/test_wp4_download_popup_template.py` — passed
- `node --check static/wp4_experiment_downloads.js` — passed
- `python -m compileall -q wp4/web.py` — passed

**Limitation:** A full Flask server/browser integration run could not be completed in the packaging environment because Flask was not installed and network package installation was unavailable. Please run the application on the team's configured computer and click one saved experiment to confirm the appearance and actual file downloads.

## Run it

Extract the ZIP, open `ICT_Project_B_Fixed_Solution`, start it with `START_WINDOWS.bat`, open **Experiments** and click a saved experiment name. Three download choices should appear in the popup. The download contents are unchanged by this UI-only update.
