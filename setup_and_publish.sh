#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# ── 1. Create .gitignore ──
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.pyc
*.pyo
*.egg-info/
.eggs/
dist/
build/
.venv/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# pytest
.pytest_cache/

# LaTeX build artifacts
latex/*.aux
latex/*.log
latex/*.out
latex/*.toc
latex/*.bbl
latex/*.blg
latex/*.pdf
latex/*.fdb_latexmk
latex/*.fls
latex/*.synctex.gz

# Secrets (never commit these)
.env
*.pem
credentials.json
EOF

# ── 2. Initialize git repo ──
git init
git add -A
git status

echo ""
echo "=== Review the staged files above ==="
echo ""
read -p "Proceed with commit? (y/n) " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 1
fi

git commit -m "Initial commit: clean health dashboard v0.4.2

Multi-pathogen latent-incidence estimator (COVID-19, influenza, RSV)
with 50-state + county synthetic demo, interactive choropleth dashboard,
and LaTeX manuscript."

echo ""
echo "=== Local repo ready ==="
echo ""

# ── 3. Create GitHub repo (optional) ──
read -p "Create a GitHub repo and push? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    read -p "Repo name [arva-choo-health-dashboard]: " REPO_NAME
    REPO_NAME=${REPO_NAME:-arva-choo-health-dashboard}

    read -p "Public or private? (public/private) [public]: " VISIBILITY
    VISIBILITY=${VISIBILITY:-public}

    gh repo create "$REPO_NAME" --"$VISIBILITY" --source=. --push

    echo ""
    echo "=== Pushed to GitHub ==="
    echo ""
fi

echo "Done. Next steps for Netlify:"
echo ""
echo "  1. Go to https://app.netlify.com"
echo "  2. Click 'Add new site' → 'Import an existing project'"
echo "  3. Connect your GitHub repo"
echo "  4. Set these build settings:"
echo "       Base directory:    dashboard/static"
echo "       Build command:     (leave blank)"
echo "       Publish directory: dashboard/static"
echo "  5. Click 'Deploy site'"
echo ""
echo "Your dashboard will be live in ~30 seconds."
