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
`https://raw.githubusercontent.com/learnsyslab/tum-website/refs/heads/main/news.html`).
Add an item at the top of `news.yaml` and open a pull request:

```yaml
items:
  - date: 2026-12-01
    text: Our paper XYZ was accepted at ICRA 2027!
    url: https://arxiv.org/abs/...     # optional, https:// only
```
To link only one word, write it as `[word](https://...)` inside `text`. The newest 5 are shown. Preview: `python build_news.py --preview` → `preview_news.html`.

The same build writes `news_page.html`, the **News page** (Our Lab → News, `/lsy/lab/news/`,
CurlContent URL `https://raw.githubusercontent.com/learnsyslab/tum-website/refs/heads/main/news_page.html`)
with every item. For a paper announcement, give the item an `id:` and `papers:` (title,
authors, image in `news_images/`, links; see the top of `news.yaml`) and link to it from the
text with `[Two papers](#<id>)`. Preview: `preview_news_page.html`.

Until that TYPO3 page exists (`NEWS_PAGE = None` in `build_news.py`), `#<id>` links go to a
standalone page instead: `news/<id>.html`, served by GitHub Pages at
`https://learnsyslab.github.io/tum-website/news/<id>.html` (TUM colours and font, real CSS;
images from `news_images/`).

## Robots page

`robots.html` is the Robots page (Our Lab → Robots, CurlContent element pointing to
`https://raw.githubusercontent.com/learnsyslab/tum-website/refs/heads/main/robots.html`).
Each robot in `robots.yaml` has a name, a photo in `robot_photos/` (shown whole, never
cropped), an optional `text:` and an optional `loop:`, a short silent clip that plays
over the photo:

```yaml
  - name: Clearpath Jackal
    photo: robot_photos/clearpath-jackal.jpg
    loop: /fileadmin/w00cgn/lsy/videos/loop_clearpath-jackal.mp4
    text: Safe crowd navigation with [SICNav-Diffusion](https://...).
```
Loops are animated WebP images (the TUM CMS deletes `<video>` tags, but keeps
images), uploaded to TUM fileadmin (`fileadmin/w00cgn/lsy/videos/`); keep a copy in
`robot_loops/`. To make one, cut a few seconds of the best moment, crop to 4:3:
`ffmpeg -ss 12 -t 6 -i in.mp4 -vf "crop=ih*4/3:ih,scale=640:480:flags=lanczos,fps=15,drawbox=y=474:w=640:h=6:color=0xf0f5fa:t=fill" -c:v libwebp_anim -q:v 75 -loop 0 -an robot_loops/loop_<robot>.webp`
(`-ss` start, `-t` length; add `setpts=PTS/2,` before `scale` for 2x speed; the drawbox
paints the bottom rows in the card colour, which hides a seam; raise `-q:v` for dark
clips). Until the file is uploaded, the card simply shows the photo. Preview: `python build_robots.py --preview`,
then `python -m http.server 8000` and open http://localhost:8000/preview_robots.html.

## Home page banner

`home/banner.html` is the moving banner on the Home page (CurlContent element under the
welcome heading, URL `https://raw.githubusercontent.com/learnsyslab/tum-website/refs/heads/main/home/banner.html`).
It shows `home/home_banner.webp`, a 3x2 grid of robot clips (animated WebP, 1464x732),
which must be uploaded to TUM fileadmin as `fileadmin/w00cgn/lsy/videos/home_banner.webp`.
The TUM CMS deletes `<picture>` (with the image inside), so there is one file for all screens.
Upload it as a file and link it from the CurlContent HTML: a TYPO3 image element would
process the picture and stop the animation.

## Home page highlights

`home/highlights.html` is the "Highlights" section on the Home page (CurlContent element
under the banner, URL `https://raw.githubusercontent.com/learnsyslab/tum-website/refs/heads/main/home/highlights.html`):
big news such as press releases and awards, the newest 3 shown. Add an item at the top of
`home/highlights.yaml` with its photo in `home/highlight_photos/` and open a pull request:

```yaml
highlights:
  - date: 2026-11-23
    kicker: In the press
    title: "Self-reflective" robot recognizes its limitations
    text: One or two sentences.
    photo: home/highlight_photos/self-reflective-robot.jpg
    links:                      # buttons; the first is filled and is also the photo's link
      - text: TUM press release
        url: https://www.tum.de/...
      - text: Video
        url: https://www.linkedin.com/posts/...
```
Preview: `python build_highlights.py --preview` → `preview_highlights.html`.
