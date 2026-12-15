# Deploy the HirePilot rehearsal to Render

The repository contains a Docker build that serves React at `/app/` and FastAPI at `/api/` on the same HTTPS origin. Legacy routes remain available. The preview uses synthetic AI and transcription responses and disables email delivery.

1. Push the branch containing `render.yaml` to GitHub.
2. In Render choose **New → Blueprint** and connect your GitHub repository. Select that branch.
3. Review the plan. The Blueprint creates a free Docker web service and a separate free PostgreSQL database. It generates a JWT secret and connects the database automatically. Confirm that both resources are free before deploying.
4. Wait for the service to become live. Open its `onrender.com` URL at `/app/` to reach HirePilot. Check `/keep-alive` and `/api/keep-alive` on the same origin.
5. If you test the interview, use synthetic recruiter and candidate details. The deployment uses a fresh database with the application's migrations. It does not import local records.

The free service can sleep when idle, and free Render PostgreSQL expires after 30 days. Use this deployment for a short preview. The Blueprint leaves automatic web-service deploys off. [Render free-tier limits](https://render.com/docs/free) · [Render Blueprint setup](https://render.com/docs/infrastructure-as-code)

Live providers and outbound invitations need a separate production configuration. See [candidate invitation email](candidate-invitation-email.md) for the existing Resend integration. Gmail sending remains a separate feature.
