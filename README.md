# openmib.org

The public one-page site for **OpenMIB** — an open-source project to understand,
document and modify Volkswagen Group MIB3 head units.

Plain HTML + CSS, no framework, no build, no JS. Brand follows the OpenMIB
brand guide. Served at **openmib.org** from S3 behind CloudFront; a push to
`main` syncs the site files and invalidates the cache (`.github/workflows/deploy.yml`).

The access-request form posts to `/api/signup`, which CloudFront routes to the
`openmib-signup` Lambda (`backend/signup.py`). Submissions land in the
`openmib-signups` DynamoDB table and are announced through a Discord webhook
(set as `DISCORD_WEBHOOK` on the Lambda, never in this repo). The same workflow
redeploys the Lambda code on every push to `main`.

```
index.html   the page
thanks.html  landing page after the access-request form is submitted
styles.css   all styles (brand tokens)
assets/      mark (favicon), apple-touch-icon, avatar (OG)
backend/     signup Lambda source (not uploaded to the site bucket)
```

Local preview: open `index.html`. Checked at 375 / 768 / 1440 px.

> OpenMIB is an independent project and is not affiliated with or endorsed by Volkswagen AG.
