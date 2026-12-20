"""Google API Key setup guide — no OAuth, no browser consent needed.

Since your Google Drive folder is publicly shared (anyone with the link),
the agent only needs a simple API Key — takes about 2 minutes to get.

Steps:
  1. Go to https://console.cloud.google.com/apis/credentials
  2. Click "Create Credentials" → "API Key"
  3. Copy the key (looks like: AIzaSy...)
  4. In SAP Joule Studio → your agent → Configuration → Environment Variables
     Add:  GOOGLE_API_KEY = <your key>
  5. Redeploy the agent — done!

No OAuth, no refresh tokens, no browser consent flow needed.
The folder ID is already set to your shared folder.
"""

print(__doc__)
