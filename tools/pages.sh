#!/bin/sh
# Run from the repository root. Keep the offline site's relative paths intact.
set -eu
mkdir -p _site/hardware _site/mechanical
cp site/*.css site/*.js site/*.woff2 site/*.svg site/*.png site/LICENSE-*.txt _site/
cp PHC-01.zip PHC-demo.html _site/
cp hardware/PHC.pdf hardware/sourcing.csv hardware/shopping-list.csv hardware/PHC-fab-review.zip hardware/bom.csv hardware/assembly.csv _site/hardware/
cp mechanical/templates.svg mechanical/PHC.step mechanical/print.zip _site/mechanical/
for page in index.html PHC.html build.html; do
	sed -e 's|href="../README.md"|href="https://github.com/pavel-d/phc#readme"|g' \
		-e 's|href="../|href="|g' "site/$page" >"_site/$page"
done
