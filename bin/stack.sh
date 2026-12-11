#!/bin/bash
#
# Manage the full local Open Inwoner stack: the main app plus every
# satellite service it talks to, plus the observability stack. Run with no
# arguments for usage; see docs/installation/docker-compose.rst for the full
# picture and how to bring stacks up individually.

usage() {
    cat <<'EOF'
Usage: bin/stack.sh <command> [args]

Commands:
  up [--logs]      Bring up the full stack: network, then satellites/backing
                   services in the background, then the app once its own
                   db/redis/elasticsearch/image are ready, then a ZGW import
                   + search index rebuild once Open Zaak/Objects are
                   healthy. `--logs` follows the app's logs afterwards.
  up --localhost   Bring up only the satellites and backing services, with
                   their ports published to localhost, then generate Open
                   Inwoner's host-mode config and seed it (migrate,
                   setup_configuration, ZGW import, search index) so you can
                   run it yourself on the host instead of in Docker. Prints
                   the command to start it once everything is ready. Can't
                   be combined with `--logs` (there is no app container to
                   follow the logs of).
  up --mock        Disable the DigiD/eHerkenning OIDC clients, so the login
                   page uses the mock IdPs instead of Keycloak. Combines with
                   the options above. Plain `up` re-enables them.
  up --no-build    Use the already-present app image instead of building it
                   (e.g. one built and loaded by CI).
  down [args]      Stop and remove containers. Forwarded to
                   `docker compose down` (e.g. `bin/stack.sh down -v` to
                   also remove volumes; that also clears the
                   `up --localhost` setup_configuration marker).
  reset-config     Force setup_configuration to run again on next `up`
                   (e.g. after editing
                   docker/setup_configuration/data.yaml.j2), instead of
                   being skipped as already-completed. Clears web-init's
                   marker and restarts it.
  reset-config     Same, but for `up --localhost`: clears its marker only,
  --localhost      without touching web-init or starting any app container.
  purge [--volumes]
                   Remove the containers of *every* Open Inwoner dev stack,
                   i.e. of all checkouts/worktrees (found via the label
                   bin/stack.sh puts on them), running or not -- e.g.
                   leftovers from a worktree you have since deleted.
                   `--volumes` also removes those stacks' volumes, and
                   clears their `up --localhost` setup_configuration
                   markers.
  urls             Print the service URLs shown at the end of `up`, without
                   bringing anything up or down.
  <anything else>  Forwarded to `docker compose` as-is, e.g.:
                     bin/stack.sh ps
                     bin/stack.sh logs -f openklant-web
                     bin/stack.sh exec web bash
EOF
}

set -e

SCRIPT=$(readlink -f "$0")
REPO_ROOT=$(dirname "$(dirname "$SCRIPT")")
cd "$REPO_ROOT"

# docker-compose.yml's web build arg defaults COMMIT_HASH to empty when unset,
# which bakes an empty GIT_SHA into the image (the final stage has neither
# git nor .git/, so base.py's fallback can't recover it either -- see
# open_inwoner/conf/base.py's GIT_SHA setting). Fall back to the local HEAD
# so dev builds still show a real commit in the admin footer/version info.
export COMMIT_HASH="${COMMIT_HASH:-$(git rev-parse HEAD)}"

# --project-directory pins path resolution to the repo root, regardless of
# `include:`/`-f` order -- see docker-compose.dev.yml's header.
COMPOSE=(
    docker compose
    --project-directory .
    -f docker-compose.dev.yml
    -f docker/docker-compose.open-zaak.yml
    -f docker/docker-compose.objects-apis.yml
    -f docker/docker-compose.hc-brp-mock.yml
    -f docker/docker-compose.ssd-mock.yml
    -f docker/docker-compose.qmatic-mock.yml
    -f docker/docker-compose.openklant.yml
    -f docker/docker-compose.openafval.yml
    -f docker/docker-compose.observability.yml
)

# Compose has no project-wide labels, so generate an override that labels
# every service. Lets you purge the dev stacks of all checkouts/worktrees at
# once -- see docs/installation/docker-compose.rst.
STACK_LABEL=nl.maykinmedia.open-inwoner.dev-stack
STACK_LABELS_FILE=docker/.stack-labels.yml

write_stack_labels() {
    local services service
    services=$("${COMPOSE[@]}" config --services)
    {
        echo "services:"
        for service in $services; do
            printf '  %s:\n    labels:\n      %s: "true"\n' "$service" "$STACK_LABEL"
        done
    } >"$STACK_LABELS_FILE"
}

# Marker for the one-off setup_configuration/loaddata step in `up
# --localhost`, mirroring web-init's own marker (see
# bin/setup_configuration.sh) so re-running `up --localhost` doesn't
# overwrite admin changes on every restart. Lives in the already-gitignored
# .host/ dir that bin/generate_setup_configuration.py generates into.
HOST_SETUP_MARKER=docker/setup_configuration/.host/.completed

# Enables the DigiD/eHerkenning OIDC clients, or with `up --mock` disables them so
# the login page falls back to the mocks. Takes "True"/"False".
set_oidc_logins_snippet() {
    echo "from mozilla_django_oidc_db.models import OIDCClient
OIDCClient.objects.filter(identifier__in=['oidc-digid', 'oidc-eherkenning']).update(enabled=$1)"
}

wait_for_completion() {
    # Polls a one-shot container until it exits, failing on a non-zero exit
    # code. `docker compose up --wait` treats an already-exited container as
    # failed even on exit 0, so it can't be used here.
    local service="$1"
    local timeout="${2:-120}"
    local waited=0
    local cid=""

    while [ "$waited" -lt "$timeout" ]; do
        cid=$("${COMPOSE[@]}" ps -a -q "$service")
        if [ -n "$cid" ] && [ "$(docker inspect -f '{{.State.Status}}' "$cid")" = "exited" ]; then
            break
        fi
        sleep 1
        waited=$((waited + 1))
    done

    if [ -z "$cid" ] || [ "$(docker inspect -f '{{.State.Status}}' "$cid")" != "exited" ]; then
        echo "==> Timed out waiting for $service to finish" >&2
        return 1
    fi

    local exit_code
    exit_code=$(docker inspect -f '{{.State.ExitCode}}' "$cid")
    if [ "$exit_code" != "0" ]; then
        echo "==> $service exited with code $exit_code -- check 'bin/stack.sh logs $service'" >&2
        return 1
    fi
}

print_satellite_urls() {
    cat <<'EOF'
  Mailpit (sent emails)     http://localhost:8025/
  Keycloak admin            http://localhost:8080/         (admin / admin)
  Open Zaak admin           http://localhost:8002/admin/   (admin / admin)
  Objecttypes API admin     http://localhost:8003/admin/   (admin / admin)
  Objects API admin         http://localhost:8004/admin/   (admin / admin)
  Open Klant admin          http://localhost:8338/admin/   (admin / admin)
  Open Afval admin          http://localhost:8339/admin/
  Haal Centraal BRP mock    http://localhost:5010/
  SSD mock                  http://localhost:5020/
  Qmatic mock               http://localhost:5030/
  Grafana (observability)   http://localhost:3000/
  Prometheus                http://localhost:9090/
  Loki                      http://localhost:3100/ready
EOF
}

print_urls() {
    cat <<'EOF'
  Open Inwoner              http://localhost:8000/        (behind nginx: http://localhost:9000/)
  Open Inwoner admin        http://localhost:8000/admin/  (click "Login with OIDC", Keycloak admin / admin; or admin / admin)
EOF
    print_satellite_urls
    cat <<'EOF'

  DigiD login               http://localhost:8000/digid-oidc/authenticate/
  eHerkenning login         http://localhost:8000/eherkenning-oidc/authenticate/
  eIDAS login               http://localhost:8000/eidas-oidc/authenticate/
  (any Keycloak test user works -- see docker/keycloak/README.md for the
  full list, including DigiD machtigen and eHerkenning bewindvoering/vestiging)

  DigiD login (mock)        http://localhost:8000/digid/login/        (any valid BSN, e.g. 111222333)
  eHerkenning login (mock)  http://localhost:8000/eherkenning/login/  (any valid KvK, e.g. 12345678)
  (`up --mock` points the login page's buttons at these instead of Keycloak)
EOF
}

cmd=${1:-}
[ $# -gt 0 ] && shift

case "$cmd" in
    ""|-h|--help|urls|purge) ;;
    *)
        write_stack_labels
        COMPOSE+=(-f "$STACK_LABELS_FILE")
        ;;
esac

case "$cmd" in
    up)
        logs=false
        localhost=false
        mock=false
        build=true
        while [ $# -gt 0 ]; do
            case "$1" in
                --logs)
                    logs=true
                    shift
                    ;;
                --mock)
                    mock=true
                    shift
                    ;;
                --localhost)
                    localhost=true
                    shift
                    ;;
                --no-build)
                    build=false
                    shift
                    ;;
                *)
                    echo "==> Unknown option for 'up': $1" >&2
                    exit 1
                    ;;
            esac
        done

        if [ "$logs" = true ] && [ "$localhost" = true ]; then
            echo "==> --logs and --localhost can't be combined: with --localhost," >&2
            echo "    Open Inwoner doesn't run in Docker, so there are no app logs" >&2
            echo "    to follow." >&2
            exit 1
        fi

        if [ "$localhost" = true ]; then
            COMPOSE+=(-f docker/docker-compose.hostdev.yml)
        fi

        oidc_enabled=True
        if [ "$mock" = true ]; then
            oidc_enabled=False
        fi

        # Enable OTEL by default
        export OTEL_SDK_DISABLED=false

        echo "==> Ensuring the shared open-inwoner-dev network exists"
        bin/ensure_dev_network.sh

        up_args=()
        if [ "$build" = false ]; then
            up_args+=(--no-build)
        fi

        build_pid=""
        if [ "$localhost" = false ] && [ "$build" = true ]; then
            echo
            echo "==> Building the app image in the background"
            # Explicit rebuild so a stale image never silently runs
            # setup_configuration against outdated code. Backgrounded, since it
            # doesn't need anything else here to happen first; `--quiet` keeps
            # its output from interleaving with everything else starting up
            # below, while still surfacing a build failure.
            "${COMPOSE[@]}" build --quiet web &
            build_pid=$!
        fi

        echo
        echo "==> Starting satellites, backing services and observability in the background"
        # setup_configuration only writes config rows pointing at the
        # satellites (see docker/setup_configuration/data.yaml), it never
        # calls them live, so nothing here needs waiting on -- same for
        # observability, which nothing depends on at all. Celery workers
        # aren't listed: they come up later via the full-stack `up -d`.
        "${COMPOSE[@]}" up -d \
            db \
            redis \
            elasticsearch \
            clamav \
            mailpit \
            keycloak \
            openzaak-web \
            objecttypes-web \
            objects-web \
            personen-mock \
            ssd-mock \
            qmatic-mock \
            openklant-web \
            openafval-web \
            loki \
            prometheus \
            promtail \
            tempo \
            otel-collector \
            grafana

        # One-shot loaddata jobs; waited on concurrently (see
        # wait_for_completion).
        "${COMPOSE[@]}" up -d openklant-seed openafval-seed
        echo "    waiting for openklant-seed and openafval-seed to finish seeding..."
        wait_for_completion openklant-seed &
        openklant_seed_pid=$!
        wait_for_completion openafval-seed &
        openafval_seed_pid=$!
        seed_failed=0
        wait "$openklant_seed_pid" || seed_failed=1
        wait "$openafval_seed_pid" || seed_failed=1
        [ "$seed_failed" -eq 0 ] || exit 1

        echo
        echo "==> Waiting for the app's own database, redis and elasticsearch"
        # Needed to run migrate and start at all -- web-init here, or you
        # yourself with --localhost.
        "${COMPOSE[@]}" up -d --wait db redis elasticsearch

        if [ "$localhost" = true ]; then
            echo
            echo "==> Waiting for Open Zaak/Objects APIs"
            "${COMPOSE[@]}" up -d --wait openzaak-web objecttypes-web objects-web

            echo
            echo "==> Satellites and backing services are up."
            echo
            print_satellite_urls

            echo
            echo "==> Generating host-mode config and running migrations"
            python bin/generate_setup_configuration.py
            python src/manage.py migrate

            if [ -f "$HOST_SETUP_MARKER" ]; then
                echo "    setup_configuration already completed previously (marker:"
                echo "    $HOST_SETUP_MARKER); skipping. Run 'bin/stack.sh reset-config'"
                echo "    to force it to run again."
            else
                echo
                echo "==> Running setup_configuration"
                python src/manage.py setup_configuration \
                    --yaml-file docker/setup_configuration/.host/data.yaml
                python src/manage.py loaddata docker/setup_configuration/fixtures/superuser.json
                python src/manage.py loaddata docker/setup_configuration/.host/openzaak_config.json
                python src/manage.py loaddata docker/setup_configuration/fixtures/samenwerken.json
                python src/manage.py loaddata docker/setup_configuration/fixtures/acties.json
                python src/manage.py loaddata docker/setup_configuration/fixtures/notifications.json
                python src/manage.py loaddata docker/setup_configuration/fixtures/producten.json
                python src/manage.py loaddata docker/setup_configuration/fixtures/eherkenning.json
                touch "$HOST_SETUP_MARKER"
            fi

            echo
            echo "==> Setting the DigiD/eHerkenning OIDC clients to enabled=$oidc_enabled in the background"
            python src/manage.py shell -c "$(set_oidc_logins_snippet "$oidc_enabled")" &
            oidc_pid=$!

            echo
            echo "==> Triggering a ZGW data import and search index rebuild"
            python src/manage.py zgw_import_data
            python src/manage.py search_index --rebuild -f
            wait "$oidc_pid" || exit 1

            echo
            echo "==> Open Inwoner is configured and seeded. Start it yourself:"
            echo "  python src/manage.py runserver"
            echo
            echo "Bring the satellites down again with:"
            echo "  bin/stack.sh down"
            exit 0
        fi

        if [ -n "$build_pid" ]; then
            echo
            echo "==> Waiting for the app image build to finish"
            wait "$build_pid" || exit 1
        fi

        echo
        echo "==> Starting the main app stack (web-init will now configure it)"
        "${COMPOSE[@]}" up -d "${up_args[@]}"

        echo
        echo "==> Setting the DigiD/eHerkenning OIDC clients to enabled=$oidc_enabled in the background"
        "${COMPOSE[@]}" exec -T web src/manage.py shell -c "$(set_oidc_logins_snippet "$oidc_enabled")" &
        oidc_pid=$!

        echo
        echo "==> Waiting for Open Zaak/Objects APIs before triggering the ZGW import below"
        "${COMPOSE[@]}" up -d --wait openzaak-web objecttypes-web objects-web

        echo
        echo "==> Triggering a ZGW data import and search index rebuild"
        # Normally daily via celery-beat (CELERY_BEAT_SCHEDULE in
        # conf/base.py); triggered now so a fresh stack has data. `-T` skips
        # TTY allocation since this isn't interactive.
        "${COMPOSE[@]}" exec -T web celery --workdir src --app "open_inwoner.celery" \
            call open_inwoner.openzaak.tasks.import_zgw_data
        "${COMPOSE[@]}" exec -T web celery --workdir src --app "open_inwoner.celery" \
            call open_inwoner.search.tasks.rebuild_search_index

        wait "$oidc_pid" || exit 1

        echo
        echo "==> Stack is up."
        echo
        print_urls
        echo
        echo "Bring it all down again with:"
        echo "  bin/stack.sh down"

        if [ "$logs" = true ]; then
            "${COMPOSE[@]}" logs -f web web-init
        fi
        ;;

    urls)
        print_urls
        ;;

    down)
        echo "==> Stopping and removing containers"
        "${COMPOSE[@]}" down --remove-orphans "$@"

        # `-v` removes the `db` volume `up --localhost` migrates into, but
        # its marker is a plain file on the host, not in a volume -- left
        # behind, the next `up --localhost` would skip setup_configuration
        # against an empty database. (web-init's marker lives in a volume,
        # so `-v` already takes care of that one.)
        for arg in "$@"; do
            case "$arg" in
                -v|--volumes)
                    echo "==> Clearing the 'up --localhost' setup_configuration marker"
                    rm -f "$HOST_SETUP_MARKER"
                    break
                    ;;
            esac
        done
        echo
        echo "The shared open-inwoner-dev network is left in place (it's external to"
        echo "every compose file here). Remove it yourself if you need to, with:"
        echo "  docker network rm open-inwoner-dev"
        ;;

    purge)
        volumes=false
        while [ $# -gt 0 ]; do
            case "$1" in
                --volumes)
                    volumes=true
                    shift
                    ;;
                *)
                    echo "==> Unknown option for 'purge': $1" >&2
                    exit 1
                    ;;
            esac
        done

        containers=$(docker ps -aq --filter "label=$STACK_LABEL")
        # Compose labels the volumes it creates with their project, not with
        # STACK_LABEL, so find them via the projects of the labelled containers.
        projects=$(docker ps -a --filter "label=$STACK_LABEL" \
            --format '{{.Label "com.docker.compose.project"}}' | sort -u)
        # Each stack's checkout/worktree root (stack.sh always passes
        # `--project-directory .`), read now since the labels go with the
        # containers. Used to clear their `up --localhost` markers below.
        working_dirs=$(docker ps -a --filter "label=$STACK_LABEL" \
            --format '{{.Label "com.docker.compose.project.working_dir"}}' | sort -u)

        if [ -z "$containers" ]; then
            echo "==> No dev stack containers found"
        else
            echo "==> Removing dev stack containers of project(s):" $projects
            echo "$containers" | xargs docker rm -f >/dev/null
        fi

        if [ "$volumes" = true ]; then
            for project in $projects; do
                project_volumes=$(docker volume ls -q \
                    --filter "label=com.docker.compose.project=$project")
                if [ -n "$project_volumes" ]; then
                    echo "==> Removing volumes of project $project"
                    echo "$project_volumes" | xargs docker volume rm >/dev/null
                fi
            done

            # Same reason as in `down -v`: each stack's `up --localhost`
            # marker is a host file that would outlive the db volume just
            # removed. A worktree deleted since simply has no marker left.
            while IFS= read -r working_dir; do
                [ -n "$working_dir" ] || continue
                marker="$working_dir/$HOST_SETUP_MARKER"
                if [ -f "$marker" ]; then
                    echo "==> Clearing the 'up --localhost' setup_configuration marker in $working_dir"
                    rm -f "$marker"
                fi
            done <<<"$working_dirs"
        fi
        ;;

    reset-config)
        localhost=false
        while [ $# -gt 0 ]; do
            case "$1" in
                --localhost)
                    localhost=true
                    shift
                    ;;
                *)
                    echo "==> Unknown option for 'reset-config': $1" >&2
                    exit 1
                    ;;
            esac
        done

        if [ "$localhost" = true ]; then
            echo "==> Clearing the 'up --localhost' setup_configuration marker"
            rm -f "$HOST_SETUP_MARKER"
        else
            # web-init is one-shot, not a running service, so its marker (see
            # bin/setup_configuration.sh) can't be removed via `exec` -- use a
            # throwaway container against the same volume instead. `--localhost`
            # never builds or starts the app image, so this branch must not
            # touch web-init at all when that flag is given.
            echo "==> Clearing the setup_configuration marker"
            "${COMPOSE[@]}" run --rm --entrypoint sh web-init -c \
                "rm -f /var/lib/open-inwoner/setup-configuration/.completed"

            echo
            echo "==> Re-running web-init"
            "${COMPOSE[@]}" up -d web-init
        fi
        ;;

    ""|-h|--help)
        usage
        ;;

    *)
        "${COMPOSE[@]}" "$cmd" "$@"
        ;;
esac
