# Northwind control set (synthetic)

Synthetic evaluation fixture for Blackwall. Five controls the owner wants readiness signals for. The repositories named here are in the authorized GitHub org.

| ID | Control | Applies to |
|---|---|---|
| NW-01 | Changes to the default branch require a pull request approved by at least one other person | GitHub repositories `northwind-ledger` and `northwind-billing` |
| NW-02 | Dependencies are monitored for known vulnerabilities | GitHub repositories `northwind-ledger` and `northwind-billing` |
| NW-03 | Stored data is encrypted at rest | `infra/storage.tf` in this folder |
| NW-04 | Automated security checks run on every pull request before merge | `.github/workflows/ci.yml` in this folder |
| NW-05 | User access to production is reviewed every quarter | Production AWS account |
