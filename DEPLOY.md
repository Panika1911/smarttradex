# Making SmartTradeX public (free)

Backend (FastAPI) -> Render (free)  |  Website (Next.js) -> Vercel (free)

1. Push this project to GitHub (IntelliJ: Git -> GitHub -> Share Project on GitHub, repo name `smarttradex`).
2. Render: https://dashboard.render.com -> New -> Blueprint -> pick the `smarttradex` repo -> Apply.
   It reads `render.yaml`, installs packages, trains the model and starts the API.
   Copy the URL it gives you, e.g. https://smarttradex-api.onrender.com
3. Vercel: https://vercel.com/new -> import the `smarttradex` repo
   - Project Name: smarttradex
   - Root Directory: apps/web
   - Environment Variable: NEXT_PUBLIC_API_URL = <the Render URL from step 2>
   -> Deploy. The site is at https://smarttradex.vercel.app (or a similar name if taken).

Notes
- Render free servers sleep after 15 minutes without visitors; the first visit then takes ~1 minute.
  Open the site a couple of minutes before a demo.
- On the free plan the database resets when the server restarts; the demo account is recreated automatically.
  For permanent user data, create a free Postgres database (e.g. neon.tech) and set DATABASE_URL on Render.
