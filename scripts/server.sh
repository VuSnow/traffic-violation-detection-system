#!/usr/bin/env bash
# Work on the GPU server from this machine.
#   scripts/server.sh sync               make the server's src/, tests/, configs/, scripts/, docker/, review/, pyproject.toml, .dockerignore and .gitignore the same as here
#   scripts/server.sh test [args]        run pytest there, e.g. scripts/server.sh test tests/tvd -q -k "yolo and notebooks"
#   scripts/server.sh run <command>      run a command there, in the project folder, with the tvd environment first on PATH
#   scripts/server.sh review-test [args] run the review API's tests there, in review/api, with the review environment
#   scripts/server.sh review <command>   run a command there, in the project folder, with the review environment first on PATH
set -euo pipefail
HOST="${TVD_SERVER:-20.0.14.182}"
REMOTE_DIR="${TVD_REMOTE_DIR:-workspace/dungvu/traffic-violation-detection-system}"
REMOTE_ENV="${TVD_REMOTE_ENV:-workspace/dungvu/envs/tvd}"
REVIEW_ENV="${TVD_REVIEW_ENV:-workspace/dungvu/envs/review}"
# The review tests' PostgreSQL server: the tvd-review-testdb container. Each test run creates, then drops, its own database there.
# Its password stays on the server, in review/local/test-db.password (git-ignored, never synced).
SSH=(ssh -o ConnectTimeout=20 -o ServerAliveInterval=10 -o ServerAliveCountMax=3)

remote() {
    "${SSH[@]}" "$HOST" "cd ~/$REMOTE_DIR && export PATH=~/$REMOTE_ENV/bin:\$PATH && $*"
}

remote_review() {
    "${SSH[@]}" "$HOST" "cd ~/$REMOTE_DIR && export PATH=~/$REVIEW_ENV/bin:\$PATH REVIEW_TEST_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/postgres && $*"
}

case "${1:-}" in
    sync)
        # --delete removes files deleted or renamed here, so the server never runs a test that no longer exists.
        # Excluded files are neither copied nor deleted: each machine keeps its own caches, install records,
        # web build files, and review/local/ (real plates and passwords are never copied to the shared server).
        rsync -az --delete --timeout=60 -e "${SSH[*]}" --exclude '__pycache__/' --exclude '*.egg-info/' \
            --exclude 'node_modules/' --exclude 'dist/' --exclude 'review/local/' \
            src tests configs scripts docker review pyproject.toml .dockerignore .gitignore "$HOST:$REMOTE_DIR/"
        echo "synced to $HOST:$REMOTE_DIR"
        ;;
    test)
        shift
        # printf %q quotes each argument again, so that one with spaces reaches pytest as one argument.
        args=""
        if [ $# -gt 0 ]; then args=$(printf '%q ' "$@"); fi
        remote python -m pytest "$args"
        ;;
    run)
        shift
        remote "$@"
        ;;
    review-test)
        shift
        args=""
        if [ $# -gt 0 ]; then args=$(printf '%q ' "$@"); fi
        remote_review "cd review/api && python -m pytest $args"
        ;;
    review)
        shift
        remote_review "$@"
        ;;
    *)
        echo "usage: scripts/server.sh sync | test [pytest args] | run <command> | review-test [pytest args] | review <command>" >&2
        exit 2
        ;;
esac
