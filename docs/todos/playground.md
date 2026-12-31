# Website: what remains

The site is built and `.github/workflows/pages.yml` publishes it; see [docs/website.md](../website.md). Left to
do: the one-time setup on GitHub and at the DNS provider, checks in more browsers, and the optional items at the
end.

## One-time setup

In this order. The values are in docs/website.md, "Publishing".

1. Make the repository public, or have a plan that includes Pages for private repositories.
2. Settings → Pages → Source: GitHub Actions. Then run the Pages workflow and check
   `https://marvinium.github.io/tody/`.
3. Verify `tody.dev` in the account's Settings → Pages: add the TXT record it shows.
4. Enter `tody.dev` in the repository's Settings → Pages → Custom domain.
5. Add the A records for `tody.dev` and the CNAME for `www.tody.dev`.
6. Until GitHub issues the certificate, browsers cannot open the site; this is expected. Then check Enforce
   HTTPS.

## Browsers

Verified in Chrome only. Check Safari and Firefox: deep recursion in the pb interpreter may hit a smaller stack
limit, and `CompressionStream("deflate-raw")` (share links) needs a recent version.

## Optional

- First load is about 5 MB: `engine.data` is 4.4 MB, mostly `petite.boot`, `scheme.boot` and `tody.so`, which
  are already compressed. `--empetite` would drop `scheme.boot`, but `load-program` needs Chez's compiler; the
  trade-off needs measuring. Whether `strip-fasl-file` shrinks `tody.so` is untested. Reading a lesson does not
  wait for it: the expected output is in the page.
- Diagnostics marked in the editor, from `tody check --json`.
- Scheme, Core and type signature panes (`tody emit`, `tody expand --core`, `tody sig`).
- An input box for stdin.
