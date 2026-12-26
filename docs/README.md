# Documentation & Reference Library (`docs/`)

This folder tracks mission baselines, aerospace standards, engineering papers, reference designs, datasheets, and formal **CDR / Gate Audit Review Reports**.

---

## Structure

- **[`RESOURCES_CHECKLIST.md`](RESOURCES_CHECKLIST.md):** Master checklist of baseline PDFs, standards (Cal Poly CDS Rev. 14.1, NASA CubeSat 101, ECSS-Q-ST-70-12C, ECSS-E-ST-20C), CubeSat hardware/EPS/antenna papers, and flight-software references.
- **[`reviews/`](reviews/README.md):** Independent `gate_auditor` Critical Design Review (CDR) & verification reports for **Gates 2 through 6**, including root-cause remediation chains and the consolidated Rev B `[MINOR]` backlog.
- **Reference PDF Folders (`00_baseline/` – `06_datasheets/`):** Intentionally excluded from Git via `.gitignore` (`docs/**/*.pdf`) to keep repository clones lightweight (`~13 MiB`). Populate locally using [`RESOURCES_CHECKLIST.md`](RESOURCES_CHECKLIST.md) if you want offline PDF access alongside the repo.

| Local Folder | Category |
| :--- | :--- |
| `00_baseline/` | Mission structure/baseline briefing PDFs (`structure_cube.pdf`, etc.) |
| `01_standards/` | Cal Poly CDS Rev. 14.1, ECSS-Q-ST-70-12C, ECSS-E-ST-20C, NASA CubeSat 101 |
| `02_books/` | SmallSat / CubeSat design textbooks |
| `03_papers_circuits/` | EPS, CDHS, antenna, radiation/COTS (`Sinclair & Dyer`), and failure-mode papers |
| `04_papers_firmware/` | Flight software architecture papers (`F Prime`, etc.) |
| `05_reference_hw/` | Open-source benchmark CubeSat KiCad repos (OreSat, PyCubed, SatNOGS COMMS) |
| `06_datasheets/` | IC & component datasheets referenced by `hardware/` and `firmware/` |
