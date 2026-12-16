# Both adapters call this after setting up the complete backend argv and environment.
launch_backend() {
    local mode=$1
    shift
    case "$mode" in
        run) exec "$@" ;;
        prepare)
            # Resolve the executable, then stop at the exec boundary. Spawning
            # it and sending a signal would race with binding or loading weights.
            type -P "$1" >/dev/null
            ;;
        *) printf 'Unknown launch mode %s\n' "$mode" >&2; exit 2 ;;
    esac
}
