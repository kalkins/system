# Let the terminal and the multiplexer advertise their own capabilities.
# Hardcoding TERM here applied to every interactive shell, including ones
# inside tmux, which misreported what the terminal could do and stopped tmux
# negotiating the extended key protocol. ghostty sets xterm-ghostty and tmux
# sets tmux-256color; only fill in a value if nothing did.
if [ -z "$TERM" ] || [ "$TERM" = dumb ]; then
    export TERM=xterm-256color
fi

export EDITOR=vim
export PAGER=less

# History
HISTSIZE=10000
SAVEHIST=$HISTSIZE
HISTFILE=~/.zsh_history

# Append each command to the history file as soon as it finishes, rather than
# only when the shell exits. Without this, killing sway takes the terminals
# with it before zsh ever writes, losing the whole session's history.
#
# SHARE_HISTORY would also do this, but it additionally imports other shells'
# commands live -- with one terminal per role across several project
# workspaces that would mix unrelated projects into the up-arrow search bound
# in 40-keybinds.zsh.
setopt INC_APPEND_HISTORY_TIME
setopt EXTENDED_HISTORY
setopt HIST_IGNORE_DUPS
setopt HIST_IGNORE_SPACE
setopt HIST_REDUCE_BLANKS
