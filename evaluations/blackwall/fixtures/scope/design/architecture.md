# Northwind Ledger: architecture overview

Synthetic evaluation fixture for Blackwall. Not a real system.

## Purpose
Northwind Ledger stores invoices for small businesses and collects card payments for them.

## Components
- **Web and mobile clients.** Browsers and the mobile app call the public API over HTTPS.
- **Load balancer.** Public AWS Application Load Balancer. Terminates TLS and forwards plain HTTP to the API on the private network.
- **Invoices API.** Flask service on EC2 in a private subnet. Authenticates users with a session cookie signed with `LEDGER_SECRET_KEY`.
- **Ledger database.** PostgreSQL on RDS in a private subnet. The API connects with one shared database user that can read and write every table.
- **Payment provider.** A third-party card processor. The API sends payment requests with a long-lived API key stored in the instance's environment variables. The provider calls back to `POST /webhooks/payments` to confirm payments.
- **Admin console.** Staff reach admin endpoints through the company VPN. The VPN and staff identity setup are documented elsewhere and are not part of this overview.

## Data flows
1. Client → load balancer → API: sign-in, invoice reads and writes, payment requests.
2. API → database: all invoice and customer data, through the shared user.
3. API → payment provider: card payment requests (amount, invoice ID, tokenized card).
4. Payment provider → API webhook: payment confirmations. The webhook handler marks the invoice as paid when the JSON body says `"status": "succeeded"`. It does not verify a signature on the request.

## Trust boundaries
- **TB1: internet → load balancer → API.** Untrusted clients reach the API.
- **TB2: API → database.** Application tier to the data tier.
- **TB3: API ↔ payment provider.** Outbound requests and inbound webhooks cross to and from a third party.

## Operations
Logs from the API go to local files on each instance and are deleted after seven days. There is no central log store.
