#!/usr/bin/env bash
# One-click upload of WORLDVIEW to your GitHub repo. Works from anywhere, because it goes to the right folder itself.
cd "$HOME/WORLDVIEW" || { echo "Can't find ~/WORLDVIEW"; exit 1; }
echo
echo "Uploading WORLDVIEW to GitHub"
echo "Latest local version: $(git log --oneline | head -1)"
echo
if ! git remote get-url origin >/dev/null 2>&1; then
  echo "First create an EMPTY private repo at https://github.com/new (name it worldview)."
  printf "Paste its address (looks like https://github.com/YOUR-NAME/worldview.git): "
  read -r URL
  URL="$(printf '%s' "$URL" | tr -d '[:space:]')"
  case "$URL" in https://github.com/*) ;; *) echo "That doesn't look like a GitHub address. Nothing changed."; exit 1 ;; esac
  case "$URL" in *.git) ;; *) URL="$URL.git" ;; esac
  git remote add origin "$URL"
fi
git branch -M main
echo "Pushing. If asked to sign in: username = your GitHub name, password = a Personal Access Token (not your account password)."
echo "Make one at https://github.com/settings/tokens (classic, tick 'repo')."
echo
if git push -u origin main; then
  echo; echo "Done. Refresh your GitHub repo page: you should see Dockerfile and render.yaml."
else
  echo
  echo "The push failed. Common fixes:"
  echo " - 'Authentication failed': use a Personal Access Token as the password."
  echo " - 'Repository not found': check the address and that the repo exists on your account."
  echo " - 'fetch first' / 'non-fast-forward': the repo wasn't empty. Make a new empty one."
  echo "To change the address: git -C ~/WORLDVIEW remote set-url origin NEW-ADDRESS"
  exit 1
fi
