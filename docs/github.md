# How push to branch
git switch develop
git pull origin develop

git add docs/ CHANGELOG.md README.md

git commit -m "docs: add project documentation"

git push origin develop