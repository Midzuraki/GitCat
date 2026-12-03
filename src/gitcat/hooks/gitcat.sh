# gitcat terminal hook for bash and zsh (sourced from your shell profile).
# Tells the local gitcat agent which folder the terminal is in. Sends nothing else.
# If the agent is not running, this does nothing and prints nothing.

if [ -n "$GITCAT_HOME" ]; then
  __gitcat_base="$GITCAT_HOME"
elif [ "$OS" = "Windows_NT" ] && [ -n "$LOCALAPPDATA" ]; then
  __gitcat_base="$(cygpath -u "$LOCALAPPDATA" 2>/dev/null || echo "$LOCALAPPDATA")/gitcat"
else
  __gitcat_base="${XDG_DATA_HOME:-$HOME/.local/share}/gitcat"
fi
__gitcat_key=""

__gitcat_report() {
  local info port token key dir
  info="$__gitcat_base/server.info"
  [ -r "$info" ] || return 0
  command -v curl >/dev/null 2>&1 || return 0
  read -r port token < "$info"
  [ -n "$port" ] && [ -n "$token" ] || return 0

  # send only when the folder (or the agent) changed
  key="$PWD $port $token"
  [ "$key" = "$__gitcat_key" ] && return 0
  __gitcat_key="$key"

  dir="$PWD"
  if [ "$OS" = "Windows_NT" ]; then
    dir="$(pwd -W 2>/dev/null || echo "$PWD")"   # Git Bash: C:/... instead of /c/...
  fi

  # in the background, with a short timeout, so the prompt never waits
  ( printf '%s' "$dir" | curl -s -m 2 --noproxy '*' -o /dev/null -X POST \
      -H "X-Gitcat-Token: $token" --data-binary @- \
      "http://127.0.0.1:$port/cwd" >/dev/null 2>&1 & )
  return 0
}

if [ -n "$ZSH_VERSION" ]; then
  autoload -Uz add-zsh-hook 2>/dev/null && add-zsh-hook precmd __gitcat_report
elif [ -n "$BASH_VERSION" ]; then
  case ";$PROMPT_COMMAND;" in
    *";__gitcat_report;"*) ;;
    *) PROMPT_COMMAND="__gitcat_report${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
  esac
fi
