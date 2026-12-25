# ryanthecao.github.io

Case-study portfolio for Ryan Cao: plain HTML and CSS, built from one content file.

- `content.json` holds every word on the site, the lead order for each link, and the contact settings.
- `python build.py` writes `index.html` (leads with robotics), `defense/index.html` and `space/index.html`.
- `python build.py --pdf` also prints `ryan_cao_portfolio.pdf` (landscape US Letter, one project per page) from `print.css` using headless Chrome or Edge.
- `python -m unittest discover tests` checks the built pages.

## Rules the build keeps
- A number or fact with `null` in `content.json` is left out of the HTML. Fill it in to publish it.
- A picture appears only when its file exists in `photos/` (WebP, longest side 1600 px, under 300 KB). File names are in `content.json`.
- The resume link appears only when `resume.pdf` exists; the email and LinkedIn links only when set under `contact`.
- No Hason 1,000% figure, no "client sites", no GD&T, ANSYS or MATLAB claims, no Exodus Recovery.

## Before it goes live
Set `contact.email` and `contact.linkedin`, add `resume.pdf` (no phone number) and one picture for each lead project, then rebuild. Nothing is published until the owner approves it.
