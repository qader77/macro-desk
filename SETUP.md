# Setup guide

You are putting this dashboard on a free website that refreshes itself every weekday
morning, and keeping a copy you can run on your own laptop. No coding required.
Budget 20 minutes for the first setup.

---

## Part 1. Create a GitHub account

1. Go to **github.com** and click **Sign up**.
2. Use any email, pick a username, verify the email.
3. Skip the paid plans. Everything here is free.

GitHub is where the files live. A scheduled robot on their servers rebuilds the
dashboard and publishes it.

---

## Part 2. Create the repository

1. Click the **+** at the top right, then **New repository**.
2. **Repository name:** `macro-desk` (or anything you like, avoid your real name).
3. Choose **Public**. The free website feature requires a public repository.
4. Leave everything else alone and click **Create repository**.

You now have an empty project.

---

## Part 3. Upload the files

1. Unzip `iris-bias-dashboard.zip` on your computer.
2. On the new repository page, click **uploading an existing file**.
3. Drag in everything **except** the `.github` folder and the `data` folder.
   That is: the `.py` files, `dashboard.html`, `dashboard.md`, `dashboard_data.json`,
   the three `.png` files, `README.md`, and this `SETUP.md`.
4. Click **Commit changes**.

### Add the automation file

GitHub's upload page ignores folders that start with a dot, so this one is created by hand.

1. Click **Add file**, then **Create new file**.
2. In the filename box type exactly:

   ```
   .github/workflows/update.yml
   ```

   Typing the slashes creates the folders automatically.
3. Paste the entire block below into the large text area.

```yaml
name: Update bias dashboard

on:
  schedule:
    - cron: "45 10 * * 1-5"
    - cron: "45 21 * * 1-5"
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Check out the repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip

      - name: Install dependencies
        run: pip install pandas numpy matplotlib

      - name: Build the dashboard
        run: python macro_dashboard.py

      - name: Collect the site
        run: |
          mkdir -p site
          cp dashboard.html site/index.html
          cp dashboard.md site/ || true
          cp *.png site/

      - name: Upload the site
        uses: actions/upload-pages-artifact@v3
        with:
          path: site

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```

4. Click **Commit changes**.

---

## Part 4. Turn on the website

1. In the repository, click **Settings** (top menu).
2. In the left sidebar click **Pages**.
3. Under **Build and deployment**, set **Source** to **GitHub Actions**.

That is the only setting. Do not pick "Deploy from a branch".

---

## Part 5. Run it once

1. Click the **Actions** tab.
2. If a button appears saying you understand the workflows, click it.
3. In the left sidebar click **Update bias dashboard**.
4. On the right, click **Run workflow**, then the green **Run workflow** button.
5. Wait about two minutes. A green tick means it worked.

Your address is:

```
https://YOUR-USERNAME.github.io/macro-desk/
```

Replace `YOUR-USERNAME` with your GitHub username. It also appears in
**Settings → Pages** once the first deploy finishes.

---

## Part 6. Put it on your phone

1. Open the address in Safari or Chrome.
2. Tap **Share**, then **Add to Home Screen**.

It opens like an app. The numbers refresh themselves at about 05:45 and 16:45 New York
time on weekdays, so the morning view is ready before the US open.

---

## Part 7. Running it locally

You do not need this if the website works. It is here for when you want to refresh on
demand or the internet is down.

1. Install Python from **python.org** (tick "Add Python to PATH" on Windows).
2. Open a terminal in the folder.
3. Run:

   ```
   pip install pandas numpy matplotlib
   python macro_dashboard.py
   ```

4. Open `dashboard.html` by double-clicking it.

---

## If something goes wrong

**Red X in Actions.** Click the failed run, click the red step, read the last few lines.
The most common cause is Yahoo Finance rate-limiting the request. Click **Re-run jobs**
and it usually passes. If it keeps failing, tell me the error text.

**The page shows 404.** Wait two minutes after the first successful run, then reload.
Check that Settings → Pages says "Your site is live at ...".

**The page never updates.** Check the Actions tab for recent runs. Scheduled runs can be
delayed by up to 20 minutes, and GitHub pauses schedules on repositories with no activity
for 60 days. Open the Actions tab and run it manually once to wake it up.

**A date looks wrong.** Calendar dates for CPI, PCE, retail sales and PPI are generated
from publication rules, not from the official schedule. Confirm against the BLS or BEA
site before you trade an event.

---

## Privacy

Your repository is public, so anyone with the link can see the dashboard. It contains no
personal information and no positions. The consensus numbers you type and the daily plan
you write are stored in your own browser only and are never uploaded.

If you want the site private, GitHub requires a paid plan for Pages on private
repositories. A simpler alternative is to keep the repo public and give the repository a
generic name.
