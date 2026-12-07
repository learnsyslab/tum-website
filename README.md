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

## Robots page

`robots.html` is the Robots page (Our Lab → Robots, CurlContent element pointing to
`https://raw.githubusercontent.com/learnsyslab/tum-website-members/refs/heads/main/robots.html`).
Each robot in `robots.yaml` has a name, a photo in `robot_photos/` (shown whole, never
cropped), an optional `text:` and a list of demo `videos:`:

```yaml
  - name: Clearpath Jackal
    photo: robot_photos/clearpath-jackal.jpg
    text: Safe crowd navigation with [SICNav-Diffusion](https://...).
    videos:
      - url: https://www.youtube.com/watch?v=...      # YouTube (best)
        title: SICNav-Diffusion
      - url: /fileadmin/w00cgn/lsy/videos/clip.mp4    # MP4 uploaded to TUM (H.264, see below)
        title: Live demo
```
Video sources the TUM page can play: YouTube links, MP4s uploaded to TUM fileadmin
(`fileadmin/w00cgn/lsy/videos/`), MP4s on `*.github.io` project pages, and LinkedIn
posts (shown as LinkedIn's embed, less nice). Clicking a photo opens the demos in the
theme's lightbox. Phone videos (.MOV, HEVC) need converting first:
`ffmpeg -i in.MOV -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -vf "scale=-2:'min(720,ih)'" -an -movflags +faststart out.mp4`
(`-an` drops the sound). Preview: `python build_robots.py --preview`, then
`python -m http.server 8000` and open http://localhost:8000/preview_robots.html.
