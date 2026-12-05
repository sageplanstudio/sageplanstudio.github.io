# Pinterest auto-posting (GitHub Actions)

Posts the 2027 schedule in `pins/plan_2027.json`: a quote pin from 14:00 and a carousel from
20:00, Tirana time, every day from 4 January to 31 December 2027. It runs free on GitHub
every hour, so a late or missed run catches up the same day, and nothing is ever posted twice.
Every post is recorded in `state/posted.json`.

On the 1st of each month a second workflow sends you a **report**: which topics got views,
saves and clicks, and which ones to stop posting. You stop a topic by adding it to
`pins/skip.txt`. That's the whole monthly routine (see the end of this guide).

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

    python scripts/get_token.py

(On Mac or Linux the command is `python3`.)

Enter the app ID and secret, approve access on Pinterest, then paste the code that
`oauth.html` shows. Pinterest asks you to allow reading and creating pins and reading your account's stats (the
stats are for the monthly report). The script saves `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET` and
`PINTEREST_REFRESH_TOKEN` as repository secrets. It never prints them.

### 4. Test
On GitHub, open the Actions tab, then **Post Pinterest pins**, then **Run workflow**:
- Leave "dry run" ticked and set "at" to `2027-01-04T21:00` to see what will be posted on 4 January.
- To test the login for real, untick "dry run" and tick "test post". One quote pin is
  posted straight away. Delete it on Pinterest afterwards.

With Trial access, pins posted this way are visible only to you. They become public once
Pinterest grants Standard access.

### 5. Make sure the report emails reach you
On the repository page, click **Watch**, then **All Activity**. GitHub then emails you each new
report, because each report is opened as an issue.

## Day to day
Nothing. If a run fails, GitHub emails you. Usual causes:

| Message in the run log | Fix |
| --- | --- |
| `Missing Pinterest secrets` | Do step 3. |
| `token refresh failed` | The login expired (unused for 60 days) or was revoked. Do step 3 again. |
| `Saving the new PINTEREST_REFRESH_TOKEN failed` | The GH_PAT token expired or lost access. Redo step 2, then step 3. |
| `FAILED ... (4xx)` on one pin | Usually an image link. The run retries every hour until midnight. |
| `covered by the manual backup` | Expected while `pins/manual_until.txt` holds a date. Empty the file to hand posting back to the robot. |
| Report: `Couldn't open the report issue` | Check that Issues are turned on in the repository's Settings. The report is also printed in the run log. |
| Report: many pins with `No stats` | Usually pins you deleted on Pinterest. If it's all of them, redo step 3 (the login may lack the stats permission). |

GitHub switches off scheduled workflows in a repository with no activity for 60 days. The
posting log is committed after every post, which counts as activity, so this won't happen
while pins are posting.

## Monthly routine (10 minutes)
1. On the 1st you get an email: "Pinterest report: <month>". Open it.
2. Look at the topic table. Topics at the top send people to your shop; topics at the bottom don't.
3. If the report suggests lines for your skip list and you agree, open `pins/skip.txt` on
   github.com, click the pencil, paste the lines at the bottom and click **Commit changes**.
   From then on those pins are skipped. To bring a topic back, delete its line.
4. If a topic is clearly winning, that's the one to make new pins about when you next make designs.

To see a report on demand: Actions, then Monthly Pinterest report, then Run workflow
(leave "dry run" ticked to see it in the log only).

The first report (1 February) will be small: new pins take a few weeks to get going.

## Backup: posting by hand (if Pinterest hasn't approved the app)
If the robot can't post yet (still waiting for Pinterest), schedule a month by hand:

1. On your computer, in this repository's folder: `python scripts/make_backup.py 2027-02`
   (any month; it writes `backup/2027-02/`).
2. Pinterest, then Settings, then **Bulk create Pins**. Upload `quotes.csv`, then `tips-covers.csv`.
   Each file schedules a month of pins in one go, at 14:00 and 20:00 Tirana time.
   Pinterest schedules about 30 days ahead, so upload each month in the last days of the month before.
3. `tips-covers.csv` posts each tip carousel's first slide as a single image (for January to March
   it uses a version without the "swipe" line). If your account can make real carousels, use
   `carousels.html` instead: it lists each carousel with its 5 slides and copy buttons.
4. Write the last date you scheduled (e.g. `2027-02-28`) into `pins/manual_until.txt` and commit it.
   The robot then leaves those days alone, so nothing gets posted twice if Pinterest approves it meanwhile.

## Pausing
Actions tab, then Post Pinterest pins, then the "..." menu, then **Disable workflow**.
To skip a single topic instead, use `pins/skip.txt`.
