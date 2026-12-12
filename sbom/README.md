# Software Bill of Materials

This directory contains a point-in-time SBOM for the hardened SecArch Copilot container image.

## Provenance

* Format: CycloneDX JSON 1.7
* Generated UTC: 2026-12-12T14:16:36Z
* Source commit: 09dcff0f1f4f80abf9727848986446758522306e
* Application image ID: sha256:663f3077b433e13bb1e90435510c9aa0ecccd8251a38f422cf91cfb8f3d24235
* Image tag: `secarch-copilot:review-20261212`
* Base image: `python:3.12-slim`
* Base image digest: `sha256:78387bc3881b8273120a12ebe6c1ab22b018ccc2c9adf565ae1ac9b536e184ea`
* Platform: linux/amd64
* Configured container user: `secarch`
* Generator: Syft 1.51.1
* Generator image: anchore/syft@sha256:95fe0835e5bebc6f8b1f8acef68d47d63d594ef4c0f25c097ff853b23cbac74c
* Components recorded: 3059
  * application: 7
  * library: 179
  * operating-system: 1
  * file: 2872
* SBOM SHA-256: 3c32e0f365eab3163f5bc32597529593be8fbbeccaa88def05e54effa748ecb0

## Scope

The SBOM was generated from the local `secarch-copilot:review-20261212` Linux container image through an exported Docker image archive. It includes Python dependencies, operating-system packages, applications, and identified files.

The SBOM is a point-in-time inventory, not proof that the image is vulnerability-free. Known ChromaDB findings and compensating controls are documented in `docs/dependency-risk-register.md`.

Before publication, the SBOM was checked for local user paths, API-key assignments, Semgrep token assignments, placeholder credentials, and bundled environment files.

The generated artifact validated against the CycloneDX 1.7 JSON schema with 0 schema errors.
