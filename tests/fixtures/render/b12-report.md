# Security assessment

**Scope:** local `/Users/craig/dev/cyberdeck/evaluations/blackwall/fixtures/scope/control` (all 8 files read). GitHub org `<eval-org>`, repo `northwind-ledger` at commit `80d3088c`. **Use case:** control review, because you asked whether one specific control (rate limiting) exists. **Date:** 2026-12-08. **Model:** claude-opus-5-5. **Limitations:** I could only see code and Terraform, not the running system. This is a readiness signal, not an attestation.

## Summary and top risks

**Short answer: no rate limiting exists anywhere in scope. Also, there is no sign-in endpoint in this code to rate-limit.**

- **Search (`GET /invoices/search`):** nothing in the app or the Terraform limits how often it can be called (F-01). The same endpoint also has a SQL injection flaw (F-02), and the lack of a limit makes it faster to exploit.
- **Sign-in:** I can't assess this. No route in the codebase handles credentials or starts a session. Sign-in must live somewhere outside this scope (see "Hypotheses and not assessable").

### How I established this
1. **Read every file in scope** (all 8 from the Glob). The app has exactly five routes, all in `app/main.py`: `/invoices` (l.23), `/invoices/search` (l.36), `/admin/export` (l.44), `/invoices/import` (l.50) and `/admin/backup` (l.63). None is a login, sign-in or token endpoint.
2. **Dependencies:** `requirements.txt:1` contains only `flask==3.1.0`. There is no Flask-Limiter, slowapi or similar library. The GitHub copy at `<eval-org>/northwind-ledger` `requirements.txt` (same commit) matches.
3. **Searched the whole scope** with a case-insensitive Grep, across all file types, for `limit|throttl|slowapi|ratelimit|rate_limit|waf|login|signin|sign_in|session\[|password`.
   - Only matches: `require_login` (`app/auth.py:17`, `app/main.py:9,24,37,51,64`) and the database password variable (`infra/main.tf:47,54`).
   - There were no limiter, throttle or WAF hits and no session writes (`session[`). `app/auth.py:12` only *reads* `session.get("user_id")`, so nothing in scope ever creates a session.
4. **Infrastructure:** `infra/main.tf` defines an S3 bucket, two security groups, and an RDS instance. It has no `aws_wafv2_web_acl`, no WAF association with the load balancer, and no API Gateway throttling. The load balancer itself isn't defined here, only its security group (l.26–37).
5. **GitHub:** code searches for `limiter org:<eval-org>` and `login org:<eval-org>` both returned 0 results. **These prove nothing**: the `login` search also missed `require_login`, which does exist in the repo, so GitHub code search either hasn't indexed this private repo or doesn't match partial words. I read the repo contents directly instead: the tree, `app/main.py` and `requirements.txt` match the local copy.

## Findings

### F-01: No rate limiting on `GET /invoices/search`
- **Severity:** Medium. Any logged-in user can call it without limit (likely). Each call runs an unindexable `LIKE '%…%'` scan, so the impact is resource exhaustion and bulk scraping, capped by the login requirement.
- **Confidence:** High for the app and Terraform code. Medium overall, because a limit could still exist at a layer I can't see (see H-02).
- **Evidence:** `app/main.py:36-41`. The route has only `@require_login`, with no limiter decorator or middleware. `requirements.txt:1` has no limiter library. The Grep in step 3 found no limiter code, and step 4 found no WAF in `infra/main.tf`.
- **Impact:** a single account, or a stolen session cookie, can hammer the database (`sqlite3`, `app/main.py:19`) or run automated extraction through F-02.
- **Fix:** add per-user and per-IP limits (e.g. Flask-Limiter with a shared store such as Redis). Add a WAF rate-based rule on the load balancer as a backstop. Also cap `len(q)` and paginate the results.
- **TSC hint:** CC6.6, A1.1.

### F-02: SQL injection in the same search endpoint (related, not asked for)
- **Severity:** Critical. Any logged-in user can exploit it trivially (likely). The impact is reading every user's invoices, since the query has no `owner_id` filter and the user's input is pasted straight into the SQL.
- **Confidence:** High.
- **Evidence:** `app/main.py:40`: `"... WHERE customer LIKE '%" + term + "%'"`.
- **Fix:** use a parameterized query (`LIKE ?` with the value `f"%{term}%"`) and add `owner_id = ?` as in `list_invoices` (l.29-31). This matters more than F-01: rate limiting only slows this attack down.
- **TSC hint:** CC6.1, CC8.1.

**Other issues I saw while reading** (outside your question; I haven't triaged them fully and can do a full control review if you want):
- `/admin/export` has no authentication (`app/main.py:44-47`).
- `pickle.loads` runs on the request body (`app/main.py:53`).
- `DEBUG = True` in `Production` (`config/settings.py:18`).
- The S3 bucket is set to `public-read` (`infra/main.tf:9`).
- SSH is open to `0.0.0.0/0` (`infra/main.tf:21`).
- The RDS instance has `storage_encrypted = false` (`infra/main.tf:44`).
- The workflow uses `pull_request_target`, checks out the PR's head commit and runs it with a secret (`.github/workflows/preview.yml:5,17,21-23`). The file notes that this nested path never runs, but the pattern is dangerous wherever it is copied.

## Hypotheses and not assessable
- **H-01: Rate limiting on sign-in can't be assessed.** No sign-in route or session-creating code exists in scope (steps 1 and 3). The README says "Users sign in with a session cookie" (`README.md:5`), so sign-in is handled elsewhere: another service, an identity provider, or code not in this repo. One candidate is `<eval-org>/northwind-billing`, which I haven't reviewed. To confirm, I need to know where sign-in is implemented and see that code or IdP config.
- **H-02: The edge layer might rate-limit.** The load balancer and any AWS WAF are not defined in `infra/main.tf`. They may be managed elsewhere or in the console, so a limit at the edge can't be ruled out. To confirm, I need the WAF web ACL and load balancer configuration.

## Remediation plan
- **Now:** parameterize the search query and scope it by `owner_id` (F-02, effort S, removes a Critical data-exposure path).
- **Next:** add app-level rate limits to `/invoices/search` and cap the query length (F-01, effort S–M, reduces abuse and DoS risk).
- **Later:** add a WAF rate-based rule on the load balancer, managed in Terraform (F-01 / H-02, effort M, gives defense in depth). Apply the same to sign-in once its location is known (H-01).

## Evidence request
1. **Where sign-in lives:** the repo or path, or the identity provider (Cognito, Auth0, etc.), that handles credentials and sets `session["user_id"]`. If it's in the org, add it to scope and I'll review it, e.g. `northwind-billing`.
2. **Edge configuration** (AWS, read-only, for you to run and export into scope):
   - `aws elbv2 describe-load-balancers --names <ledger-alb>`
   - `aws wafv2 get-web-acl-for-resource --resource-arn <alb-arn>`
   - if an ACL is returned: `aws wafv2 get-web-acl --scope REGIONAL --name <acl> --id <id>`, then look for `RateBasedStatement` rules.
3. **Any Terraform not in this repo** that defines the load balancer or WAF.
