#!/bin/sh
# Run from the repository root. Keep the offline site's relative paths intact.
set -eu
mkdir -p _site/hardware _site/mechanical
cp site/*.css site/*.js site/*.woff2 site/*.svg site/*.png site/LICENSE-*.txt _site/
cp PHC-01.zip _site/
cp hardware/PHC.pdf hardware/sourcing.csv _site/hardware/
cp mechanical/PHC.step mechanical/print.zip _site/mechanical/
for page in index.html PHC.html; do
	sed -e 's|href="../README.md"|href="https://github.com/pavel-d/pocket-hacker-communicator#readme"|g' \
		-e 's|href="../|href="|g' "site/$page" >"_site/$page"
done
