# Fraud detection maintenance instructions

Protect the accepted dataset version, publisher licence and SHA-256, chronological partitions, frozen model identity and human-review controls. Never replace the accepted dataset with a convenient mirror or synthetic data for model evaluation. Synthetic fixtures may test mechanics only. Do not ignore vulnerability findings or allow test skips to pass CI.

Follow the existing validation order in .github/workflows/ci.yml, including repository hygiene, pip-audit, model restoration, full PostgreSQL-backed verification and the Compose job. Update CodeQL init and analyze together. Document changed assumptions and evidence before claiming any release result. Never present model scores as real financial decisions.
