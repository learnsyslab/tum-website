# LSY team page

`team.html` is the team page fragment for https://www.ce.cit.tum.de/lsy/lab/team/.
The TUM TYPO3 page pulls it in with the **CurlContent** plugin, the same way the
Publications page uses `index.html` in `learnsyslab/tum-website-assets`.
Do not edit `team.html` by hand: it is rebuilt from `members.yaml`.

## Add or update yourself

1. Edit `members.yaml` (on GitHub with the pencil icon is fine). Find your group and add or change your entry:
   ```yaml
   - name: Jane Doe
     photo: photos/jane-doe.jpg      # add the file in the same pull request (square, >= 300 px)
     email: jane.doe@tum.de
     scholar: https://scholar.google.com/citations?user=XXXX
     website: https://janedoe.github.io/
     linkedin: https://www.linkedin.com/in/janedoe/          # optional
     github: https://github.com/janedoe                      # optional
   ```
   Write umlauts and accents normally; the build turns them into HTML entities.
2. Open a pull request. The Action builds the page and checks that every photo loads.
3. After merge, the Action commits the new `team.html`. The TUM page picks it up the
   next time TYPO3 refreshes its CurlContent cache.

Leaving the lab? Move your entry to the matching `alumni:` group with `year` and `topic`.

## Local preview

```
pip install pyyaml
python build_team.py --preview --check   # writes team.html and preview.html
```
`preview.html` is a rough mock of the TUM page (Bootstrap + Tabler from a CDN). The
real page uses the TUM theme.

## CMS constraints

The TYPO3 cleaner strips `<style>`, `<script>`, `style=""` and `<hr>`. The build only
emits theme / Bootstrap 5 classes, and warns if a tag falls outside the allowlist.
Settings at the top of `build_team.py`: `LINK_STYLE` (`icons` or `text`), `EMAIL_STYLE`
(`text`, `mailto`, `none`), `PLACEHOLDER_PHOTO`.

## Sidebar news

`news.html` is the "News" box in the right sidebar (TYPO3 page fp-lsy → Kontakt-rechts,
CurlContent element pointing to
`https://raw.githubusercontent.com/learnsyslab/tum-website-members/refs/heads/main/news.html`).
Add an item at the top of `news.yaml` and open a pull request:

```yaml
items:
  - date: 2026-12-01
    text: Our paper XYZ was accepted at ICRA 2027!
    url: https://arxiv.org/abs/...     # optional, https:// only
```
To link only one word, write it as `[word](https://...)` inside `text`. The newest 5 are shown. Preview: `python build_news.py --preview` → `preview_news.html`.
