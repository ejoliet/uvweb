# UVWeb

[Open UVWeb](https://uvweb.626733.xyz/) · [Try Instant Dataset](https://uvweb.626733.xyz/#run=https://github.com/ejoliet/playground/tree/instant-dataset/instant-dataset) · [Test runs](https://github.com/ejoliet/uvweb/actions/workflows/test.yml)

Enter `owner/repo` or a GitHub branch URL and click **Run preview**. UVWeb lists every tracked `.html` and `.htm` file, including nested files and the root index. Filter by path and click a file or press Enter for the first match. Reopen **HTML files** to switch tools. [Browse simonw/tools](https://uvweb.626733.xyz/#run=https://github.com/simonw/tools/tree/main).

Folder links open their index when available. **Browse HTML files** scans the whole branch from any folder or file. For a branch with slashes, use **Branch & folder** to specify its exact name if auto-detection fails. Browser mode falls back to a labeled, potentially older jsDelivr listing when GitHub metadata is unavailable. Use the local helper for a fresh Git listing or private repositories.

For a standalone HTML tool, paste its GitHub file URL. Try [JSON Diff](https://uvweb.626733.xyz/#run=https://github.com/simonw/tools/blob/main/json-diff.html) from [Simon Willison’s tools](https://github.com/simonw/tools/blob/main/json-diff.html). The local helper serves only that file. Links to `index.html` open the containing folder so the site can load sibling assets.

## Run on your Mac or Linux machine

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. Start the dashboard with one command.

```bash
uvx --from git+https://github.com/ejoliet/uvweb uvweb
```

To launch Instant Dataset directly, pass the GitHub URL.

```bash
uvx --from git+https://github.com/ejoliet/uvweb uvweb https://github.com/ejoliet/playground/tree/instant-dataset/instant-dataset
```

Keep Terminal open. The helper opens [the dashboard](http://127.0.0.1:8787/) in your default browser. Use `--port 0` to pick a free port or `--no-open` to print the URL without opening a browser. Press Control-C to stop all previews. Use `uvx --refresh --from git+https://github.com/ejoliet/uvweb uvweb` to refresh the helper.

## Choose a mode

**Browser mode** runs a public project in a sandboxed frame. The browser retrieves the HTML from GitHub and relative assets from jsDelivr. GitHub API quotas, CDN restrictions, root-relative paths, storage, navigation and service workers can affect compatibility. The ref picker lists the default branch plus up to 100 branches and 100 tags. Enter an exact ref and folder manually for larger repositories. When GitHub metadata requests are blocked or rate limited, simple branch URLs may load by name with cached assets. Use a full commit ID for reproducibility.

**Local mode** fetches a shallow snapshot using your existing Git HTTPS credentials, including configured SSH URL rewrites. For private projects, verify that Git can already read the repository without prompting. Paste private URLs only in the local dashboard. The public website has no access to the helper API. The Local helper button offers a command to copy or a link to open the project on a running dashboard.

The helper serves only tracked regular files beneath the selected directory on a separate loopback port with a random URL prefix. Open the preview in a new tab for service workers. Sites should use relative links. It does not run a build, install project dependencies, follow symlinks, initialize submodules or download Git LFS content. Choose a branch that includes the built site.

## Reuse a project

- Star a card or recent project to keep it in this browser. Dashboard history is scoped to the current origin and port.
- Refresh checks the branch again. Compare keeps one preview open while you select a second branch or URL. The size controls change viewport width.
- Copy a launcher link to prefill the URL. The ZIP button downloads the full repository snapshot from GitHub. For a private download, sign in to GitHub in the browser.
- Select **Use cache** with an explicit ref, or the monitor icon in local history, to reuse the last fetched snapshot. Local Git objects persist under `~/.cache/uvweb` or `UVWEB_CACHE`. Clearing history leaves these files in place. Keep the cache private.

Only run projects you trust. Page scripts run in your browser and can make network requests. Inspect the source before loading sensitive files. Never paste a URL containing credentials. Closing a preview stops its local server unless another pane uses it. Restart the helper to release previews left by a dashboard reload.

## Verify

Choose Instant Dataset, click **Open example**, and choose **site → Palomar**. Expect 5 of 12 observations. In local mode open the preview in a new tab, then use **View JSON**. The SQL console runs independently of the active filter.

```sql
SELECT count(*) AS total FROM data;
```

Run these checks from the repository root. The browser test installs the current checkout locally or the exact GitHub commit in Actions. It checks Instant Dataset and JSON Diff with the local helper, static launcher and live site.

```bash
uv run --no-project python -m unittest discover -s tests -v
uv run --no-project --with playwright playwright install chromium
uv run --no-project --with playwright python tests/browser.py
```

For a local development build, run `uvx --refresh --from . uvweb`. GitHub Pages publishes `main/docs`. The same directory is bundled in the Python wheel.
