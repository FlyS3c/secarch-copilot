# Software Bill of Materials

This directory contains a point-in-time SBOM for the hardened SecArch Copilot container image.

## Provenance

* Format: CycloneDX JSON 1.7
* Generated UTC: 2027-01-01T16:42:25Z
* Source commit: b746fcd6be3eb420b1cd60d4beecab0c6f6b487b
* Application image ID: sha256:a6b679c820d6a9f9e5e55d8c8cee4b9dbe5028311ca4f9a4cec43abd29ba5862
* Image tag: `secarch-copilot:review-20270101`
* Base image: `python:3.13-slim`
* Base image digest: `sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f`
* Platform: linux/amd64
* Configured container user: `secarch`
* Generator: Syft 1.51.1
* Generator image: anchore/syft@sha256:95fe0835e5bebc6f8b1f8acef68d47d63d594ef4c0f25c097ff853b23cbac74c
* Components recorded: 3066
  * application: 7
  * library: 179
  * operating-system: 1
  * file: 2879
* SBOM SHA-256: 8e2368c1d36aee79fbaf069649f979872c210d28fe2af6c6ae38fc61b3e46c99

## Scope

The SBOM was generated from the local `secarch-copilot:review-20270101` Linux container image through an exported Docker image archive. It includes Python dependencies, operating-system packages, applications, and identified files.

The SBOM is a point-in-time inventory, not proof that the image is vulnerability-free. Known ChromaDB findings and compensating controls are documented in `docs/dependency-risk-register.md`.

Before publication, the SBOM was checked for local user paths, API-key assignments, Semgrep token assignments, placeholder credentials, and bundled environment files.

The generated artifact validated against the CycloneDX 1.7 JSON schema with 0 schema errors.
