# Pinterest auto-posting (GitHub Actions)

Posts the 2027 schedule in `pins/plan_2027.json`: a quote pin from 14:00 and a carousel from
20:00, Tirana time, every day from 4 January to 31 December 2027. It runs free on GitHub
every hour, so a late or missed run catches up the same day, and nothing is ever posted twice.
Every post is recorded in `state/posted.json`.

Zapier covers posting until 3 January. Nothing here posts before 4 January.

## One-time setup (about 15 minutes, once Pinterest approves your app)

### 1. Add the redirect URI to your Pinterest app
developers.pinterest.com, then My apps, then your app. Under Redirect URIs, add exactly:

    https://sageplanstudio.github.io/oauth.html

(The field stays locked until Trial access is approved.)

### 2. Create a GitHub token so the workflow can renew the Pinterest login
Pinterest replaces the login token every time it's used, so the workflow must save the new
one. GitHub only lets it do that with a token you create:

1. github.com, then Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token.
2. Name: `pinterest-autopost`. Expiration: a custom date after 31 Dec 2027 (or the longest allowed).
3. Resource owner: **sageplanstudio**. Repository access: **Only select repositories**, then `sageplanstudio.github.io`.
4. Permissions: Repository permissions, then **Secrets: Read and write**. Nothing else.
5. Generate, then save it as a repository secret:

       gh secret set GH_PAT --repo sageplanstudio/sageplanstudio.github.io

   Paste the token when asked. If the organization asks you to approve the token, approve it under
   the organization's Settings, Personal access tokens, Pending requests.

### 3. Log in to Pinterest once
On your computer, in this repository's folder:

    python3 scripts/get_token.py

Enter the app ID and secret, approve access on Pinterest, then paste the code that
`oauth.html` shows. The script saves `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET` and
`PINTEREST_REFRESH_TOKEN` as repository secrets. It never prints them.

### 4. Test
On GitHub, open the Actions tab, then **Post Pinterest pins**, then **Run workflow**:
- Leave "dry run" ticked and set "at" to `2027-01-04T21:00` to see what will be posted on 4 January.
- To test the login for real, untick "dry run" and tick "test post". One quote pin is
  posted straight away. Delete it on Pinterest afterwards.

With Trial access, pins posted this way are visible only to you. They become public once
Pinterest grants Standard access.

## Day to day
Nothing. If a run fails, GitHub emails you. Usual causes:

| Message in the run log | Fix |
| --- | --- |
| `Missing Pinterest secrets` | Do step 3. |
| `token refresh failed` | The login expired (unused for 60 days) or was revoked. Do step 3 again. |
| `Saving the new PINTEREST_REFRESH_TOKEN failed` | The GH_PAT token expired or lost access. Redo step 2, then step 3. |
| `FAILED ... (4xx)` on one pin | Usually an image link. The run retries every hour until midnight. |

GitHub switches off scheduled workflows in a repository with no activity for 60 days. The
posting log is committed after every post, which counts as activity, so this won't happen
while pins are posting.

## Pausing
Actions tab, then Post Pinterest pins, then the "..." menu, then **Disable workflow**.
