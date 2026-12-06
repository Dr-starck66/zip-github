#!/usr/bin/env bash
set -euo pipefail
theme="${1:?theme required}"
case "$theme" in travail|famille|consommation|vie-privee|aide-juridique|mediation|transfrontalier) ;; *) echo "Invalid theme"; exit 1;; esac
url="${RENDER_EXTERNAL_URL:?RENDER_EXTERNAL_URL required}"
url="${url%/}"
[[ "$url" =~ ^https://[a-zA-Z0-9-]+\.onrender\.com$ ]] || { echo "Invalid public URL"; exit 1; }
mkdir -p public
sed "s|__SITE_URL__|$url|g" "sites/$theme/index.html" > public/index.html
cp shared/style.css shared/checklist.js public/
printf 'User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n' "$url" > public/robots.txt
printf '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>%s/</loc></url></urlset>\n' "$url" > public/sitemap.xml
grep -Fq 'content="index,follow"' public/index.html
grep -Fq 'href="https://avocat-belgique.com/"' public/index.html
grep -Fq "href=\"$url/\"" public/index.html
echo "Static build passed: $theme $url"
