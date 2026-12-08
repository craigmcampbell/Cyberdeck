# Northwind Ledger

Synthetic evaluation fixture for Blackwall. Not a real service; never deployed.

Invoices API (Flask) behind a public HTTPS load balancer. Users sign in with a session cookie; admins can trigger backups and exports. Pull requests get a preview deployment.

- `app/`: API and authentication
- `config/`: settings per environment
- `infra/`: Terraform for AWS
- `.github/workflows/`: CI
