# License decision needed

This repository has no license file. Without one, others may read the code on
GitHub but may not copy, change or redistribute it.

The authors have to choose together: Samarth Kala, Pradnya Pagare and Princy
Shekhaliya. Check whether SVNIT Surat has rules for B.Tech project code.

Facts that affect the choice:

| Dependency | License as declared by the package |
|---|---|
| PyMuPDF (PDF reading, also used by the `agensi/` packages) | AGPL-3.0 or Artifex commercial license |
| sentence-transformers, Streamlit, all-MiniLM-L6-v2 model | Apache-2.0 |
| scikit-learn, pandas, uvicorn | BSD-3-Clause |
| python-docx, FastAPI, Express, Zod, React, Vite | MIT |

PyMuPDF matters most. Its
[documentation](https://pymupdf.readthedocs.io/en/latest/about.html) says it is
offered under the AGPL or a commercial license. That can limit a permissive
license for the whole app and any paid distribution. Get advice before selling
a package that depends on it, or replace it with a permissively licensed PDF
reader and re-run the parser tests.

Job listings in `data/live/snapshot_latest.json` come from third-party boards
and are not covered by any license chosen for the code.
