# Candidate invitation email

HirePilot sends interview invitations to the address the recruiter enters, including Gmail addresses. The existing PostgreSQL outbox submits each invitation to Resend. Provider acceptance is separate from confirmed inbox delivery. The email contains a private React interview link. Possession of that link confirms access to the invitation email and is not a Google sign-in or verification of a person's identity. Recipients should keep it private.

## Deployment configuration

1. Add a domain you control to Resend and verify the DNS records. Use a sender address on that verified domain. Gmail is a recipient provider in this setup. See [Resend domains](https://resend.com/docs/dashboard/domains/introduction).
2. Deploy React at `/app/` on your public HTTPS frontend and configure its existing `/api` proxy to reach FastAPI. Set `FRONTEND_URL` to the HTTPS origin without a path.
3. Set deployment secrets and configuration through the hosting environment.

| Setting | Value |
| --- | --- |
| `HIREPILOT_EMAIL_FROM` | Verified sender such as `HirePilot <interviews@example.com>` |
| `FRONTEND_URL` | Public frontend origin such as `https://interviews.example.com` |
| `RESEND_API_KEY` | Sending-only key for your verified domain |
| `HIREPILOT_EMAIL_VERIFICATION_SECRET` | 32 random bytes as 64 hex characters, shared across backend workers |
| `HIREPILOT_EMAIL_DISPATCH` | Leave unset while testing offline. Set to `1` when you are ready to send. |

The delivery worker processes eligible queued invitations once enabled. Review any existing unexpired queue items before enabling it. The isolated development launcher leaves the worker disabled. The original `.env` is outside this setup.

The emailed proof and invitation token are placed in the URL fragment, which is excluded from the initial page request. Candidate API calls pass the proof in a header. Configure request logging to exclude this header and disable link tracking for these transactional emails. Raw recruiter copy links cannot start or resume an interview when email verification is enabled. Enabling verification also affects older links, so choose a cutover after outstanding interviews finish. Rotating the verification secret invalidates links signed with the previous secret.

Local tests use a mocked mail provider and synthetic candidate addresses. A Gmail inbox test requires a verified production sender, a public application URL, and authorization to send to a specific test recipient.
